from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.projects.testing import make_barangay, make_project

from .models import BarangayOfficial, CityOfficial
from .utils import is_city_official


class RegisterTests(TestCase):
    def setUp(self):
        self.lahug = make_barangay("Lahug")

    def data(self, **over):
        d = {"username": "juan", "first_name": "Juan", "last_name": "Cruz", "email": "juan@example.com",
             "password1": "S3cure-pass-42", "password2": "S3cure-pass-42",
             "barangay_code": self.lahug.barangay_code}
        d.update(over)
        return d

    def test_valid_code_registers_official_for_that_barangay(self):
        r = self.client.post(reverse("register"), self.data())
        self.assertRedirects(r, reverse("my_projects"))
        user = get_user_model().objects.get(username="juan")
        self.assertEqual(user.barangay_official.barangay, self.lahug)
        self.assertFalse(user.is_staff)

    def test_code_is_case_and_space_insensitive(self):
        code = f" {self.lahug.barangay_code.lower()} "
        self.client.post(reverse("register"), self.data(barangay_code=code))
        self.assertTrue(BarangayOfficial.objects.filter(barangay=self.lahug).exists())

    def test_wrong_code_is_rejected(self):
        r = self.client.post(reverse("register"), self.data(barangay_code="ZZZZ-ZZZZ"))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(get_user_model().objects.filter(username="juan").exists())

    def test_duplicate_email_rejected(self):
        get_user_model().objects.create_user("other", email="JUAN@example.com", password="x12345678!")
        self.client.post(reverse("register"), self.data())
        self.assertFalse(get_user_model().objects.filter(username="juan").exists())


class CityRegisterTests(TestCase):
    def data(self, **over):
        d = {
            "username": "cpdo_new",
            "first_name": "Maria",
            "last_name": "Santos",
            "email": "maria@example.com",
            "password1": "S3cure-pass-42",
            "password2": "S3cure-pass-42",
            "city_code": settings.CITY_OFFICIAL_CODE,
        }
        d.update(over)
        return d

    def test_get_renders_city_register_page(self):
        r = self.client.get(reverse("register_city"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Register as a city official")
        self.assertContains(r, "city_code")

    def test_valid_code_registers_city_official(self):
        r = self.client.post(reverse("register_city"), self.data())
        self.assertRedirects(r, reverse("my_projects"))
        user = get_user_model().objects.get(username="cpdo_new")
        self.assertTrue(CityOfficial.objects.filter(user=user).exists())
        self.assertTrue(is_city_official(user))
        self.assertFalse(user.is_staff)
        self.assertFalse(BarangayOfficial.objects.filter(user=user).exists())

    @override_settings(CITY_OFFICIAL_CODE="CPDO-TEST-99")
    def test_code_is_case_and_space_insensitive(self):
        r = self.client.post(reverse("register_city"), self.data(city_code=" cpdo-test-99 "))
        self.assertRedirects(r, reverse("my_projects"))
        user = get_user_model().objects.get(username="cpdo_new")
        self.assertTrue(CityOfficial.objects.filter(user=user).exists())

    def test_wrong_code_is_rejected(self):
        r = self.client.post(reverse("register_city"), self.data(city_code="WRONG-CODE"))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(get_user_model().objects.filter(username="cpdo_new").exists())
        self.assertFalse(CityOfficial.objects.exists())

    def test_duplicate_email_rejected(self):
        get_user_model().objects.create_user("other", email="MARIA@example.com", password="x12345678!")
        r = self.client.post(reverse("register_city"), self.data())
        self.assertEqual(r.status_code, 200)
        self.assertFalse(get_user_model().objects.filter(username="cpdo_new").exists())

    def test_authenticated_user_redirects_to_my_projects(self):
        user = get_user_model().objects.create_user("existing", password="pw12345!")
        self.client.force_login(user)
        r = self.client.get(reverse("register_city"))
        self.assertRedirects(r, reverse("my_projects"))


class MyProjectsTests(TestCase):
    def setUp(self):
        self.mine = make_project("Lahug")
        self.other = make_project("Mabolo", project_name="Other barangay")
        user = get_user_model().objects.create_user("lahug", password="pw12345!")
        BarangayOfficial.objects.create(user=user, barangay=self.mine.barangays.first())
        city_user = get_user_model().objects.create_user("cpdo", password="pw12345!")
        CityOfficial.objects.create(user=city_user)

    def test_login_required(self):
        self.assertEqual(self.client.get(reverse("my_projects")).status_code, 302)

    def test_scoped_to_own_barangay(self):
        self.client.login(username="lahug", password="pw12345!")
        r = self.client.get(reverse("my_projects"))
        self.assertEqual(list(r.context["projects"]), [self.mine])
        self.assertNotContains(r, "Update status")

    def test_city_official_sees_all_projects_and_update_links(self):
        self.client.login(username="cpdo", password="pw12345!")
        r = self.client.get(reverse("my_projects"))
        self.assertCountEqual(list(r.context["projects"]), [self.mine, self.other])
        self.assertContains(r, reverse("update_status", args=[self.mine.code]))
        self.assertContains(r, reverse("update_status", args=[self.other.code]))
