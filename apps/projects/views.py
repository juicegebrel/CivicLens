from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

from apps.accounts.decorators import city_official_required
from apps.accounts.utils import is_city_official, user_barangay

from .forms import ProjectStatusForm
from .models import Barangay, Project, Status
from .services import filter_projects

WITH_BARANGAYS = "barangay_links__barangay"


def _safe_next_url(request):
    next_url = request.POST.get("next") or request.GET.get("next") or ""
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return next_url
    return ""


def project_list(request):
    qs = filter_projects(Project.objects.prefetch_related(WITH_BARANGAYS), request.GET)
    page_obj = Paginator(qs, 10).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "projects/project_list.html", {
        "page_obj": page_obj,
        "result_count": page_obj.paginator.count,
        "barangays": Barangay.objects.all(),
        "statuses": Status.choices,
        "f": request.GET,
        "querystring": params.urlencode(),
        "can_update": is_city_official(request.user),
    })


def project_detail(request, code):
    project = get_object_or_404(Project.objects.prefetch_related(WITH_BARANGAYS), pk=Project.pk_from_code(code))
    barangay = user_barangay(request.user)
    can_edit = barangay is not None and any(
        link.barangay_id == barangay.pk for link in project.barangay_links.all()
    )
    return render(request, "projects/project_detail.html", {
        "project": project,
        "can_update": is_city_official(request.user),
        "can_edit": can_edit,
    })


@city_official_required
def update_status(request, code):
    project = get_object_or_404(Project, pk=Project.pk_from_code(code))
    form = ProjectStatusForm(request.POST or None, instance=project)
    next_url = _safe_next_url(request)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"{project.code} is now marked “{project.get_status_display()}”.")
        return redirect(next_url or project)
    return render(request, "projects/update_status.html", {
        "project": project,
        "form": form,
        "next": next_url,
    })
