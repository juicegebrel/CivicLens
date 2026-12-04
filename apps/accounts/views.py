from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Subquery
from django.shortcuts import redirect, render

from apps.projects.models import BarangayProject, Project
from apps.projects.services import status_summary

from .forms import CityOfficialRegisterForm, RegisterForm
from .models import BarangayOfficial
from .utils import is_city_official, user_barangay


def _register_official(request, form_class, template_name, success_message):
    """Shared registration flow for barangay and city official forms."""
    if request.user.is_authenticated:
        return redirect("my_projects")
    form = form_class(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        msg = success_message(form) if callable(success_message) else success_message
        messages.success(request, msg)
        return redirect("my_projects")
    return render(request, template_name, {"form": form})


def register(request):
    return _register_official(
        request,
        RegisterForm,
        "accounts/register.html",
        lambda form: f"Welcome! You are registered as an official of Barangay {form.barangay}.",
    )


def register_city(request):
    return _register_official(
        request,
        CityOfficialRegisterForm,
        "accounts/register_city.html",
        "Welcome! You are registered as a city official.",
    )

def projects_of_official(user):
    """
    Projects of the barangay that `user` is an official of, found with nested subqueries.

    innermost: the barangay linked to this user in BarangayOfficial
    middle:    the projects linked to that barangay in BarangayProject
    outer:     the Project rows whose id is in that list
    """
    barangay_ids = BarangayOfficial.objects.filter(user=user).values("barangay_id")
    project_ids = BarangayProject.objects.filter(
        barangay_id__in=Subquery(barangay_ids)
    ).values("project_id")
    return Project.objects.filter(pk__in=Subquery(project_ids))

@login_required
def my_projects(request):
    barangay = user_barangay(request.user)
    city_official = is_city_official(request.user)
    if city_official:
        qs = Project.objects.all()
    elif barangay:
        qs = projects_of_official(request.user)
    else:
        qs = Project.objects.none()
    qs = qs.prefetch_related("barangay_links__barangay")
    page_obj = Paginator(qs, 10).get_page(request.GET.get("page")) if city_official else None
    return render(request, "accounts/my_projects.html", {
        "barangay": barangay,
        "is_city_official": city_official,
        "projects": page_obj if page_obj is not None else qs,
        "page_obj": page_obj,
        "statuses": status_summary(qs),
        "can_edit": barangay is not None,
        "can_update": city_official,
    })
