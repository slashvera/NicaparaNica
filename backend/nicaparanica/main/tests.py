from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from main.models import Student, Tutor, Curso, Matricula, Nota


class AuthorizationTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="admin", email="admin@example.com", password="AdminPass123!"
        )
        self.student_user = User.objects.create_user(
            username="student1", email="student1@example.com", password="StudentPass123!"
        )
        self.student_other_user = User.objects.create_user(
            username="student2", email="student2@example.com", password="StudentPass123!"
        )
        self.tutor_user = User.objects.create_user(
            username="tutor1", email="tutor1@example.com", password="TutorPass123!"
        )
        self.tutor_other_user = User.objects.create_user(
            username="tutor2", email="tutor2@example.com", password="TutorPass123!"
        )

        self.student_1 = Student.objects.create(
            first_name="Stu",
            last_name="One",
            user=self.student_user,
        )
        self.student_2 = Student.objects.create(
            first_name="Stu",
            last_name="Two",
            user=self.student_other_user,
        )
        self.tutor_1 = Tutor.objects.create(
            first_name="Tut",
            last_name="One",
            user=self.tutor_user,
        )
        self.tutor_2 = Tutor.objects.create(
            first_name="Tut",
            last_name="Two",
            user=self.tutor_other_user,
        )
        self.curso = Curso.objects.create(
            codigo_curso="MAT101",
            nombre_curso="Matematica",
            year_curso=2026,
            semestre_curso=1,
            creditos_curso=4,
            id_tutor=self.tutor_1,
        )
        self.matricula = Matricula.objects.create(
            id_std=self.student_1,
            id_curso=self.curso,
            semestre=1,
            estado="Activa",
        )

    def test_student_only_sees_own_profile(self):
        self.client.force_authenticate(user=self.student_user)
        response = self.client.get(reverse("students-list"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id_std"], self.student_1.id_std)

    def test_student_cannot_read_other_student_profile(self):
        self.client.force_authenticate(user=self.student_user)
        response = self.client.get(reverse("students-detail", args=[self.student_2.id_std]))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_non_admin_cannot_create_student(self):
        self.client.force_authenticate(user=self.student_user)
        payload = {
            "first_name": "New",
            "last_name": "Student",
            "user": self.student_other_user.id,
            "gender": "O",
            "is_active": True,
        }
        response = self.client.post(reverse("students-list"), payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_student_can_only_create_own_matricula(self):
        self.client.force_authenticate(user=self.student_user)
        payload = {
            "id_std": self.student_2.id_std,
            "id_curso": self.curso.id_curso,
            "semestre": 2,
            "estado": "Activa",
        }
        response = self.client.post(reverse("matriculas-list"), payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["id_std"], self.student_1.id_std)

    def test_tutor_cannot_create_nota_for_other_tutors_course(self):
        other_course = Curso.objects.create(
            codigo_curso="HIS101",
            nombre_curso="Historia",
            year_curso=2026,
            semestre_curso=1,
            creditos_curso=3,
            id_tutor=self.tutor_2,
        )
        other_matricula = Matricula.objects.create(
            id_std=self.student_2,
            id_curso=other_course,
            semestre=1,
            estado="Activa",
        )
        self.client.force_authenticate(user=self.tutor_user)
        payload = {
            "id_matricula": other_matricula.id_matricula,
            "parcial_1": 90,
            "parcial_2": 85,
            "examen_final": 88,
        }
        response = self.client.post(reverse("nota-list"), payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_non_admin_cannot_create_user(self):
        self.client.force_authenticate(user=self.student_user)
        payload = {
            "username": "newuser",
            "password": "NewPass123!",
            "confirm_password": "NewPass123!",
            "email": "newuser@example.com",
            "is_active": True,
        }
        response = self.client.post(reverse("register-list"), payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class AuthTokenTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="studentjwt", email="studentjwt@example.com", password="StudentPass123!"
        )

    def test_token_contains_expected_contract_fields(self):
        response = self.client.post(
            reverse("token_obtain_pair"),
            {"username": "studentjwt", "password": "StudentPass123!"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(response.data["username"], "studentjwt")
        self.assertEqual(response.data["id"], self.user.id)
        self.assertIn("role", response.data)
        self.assertIn("is_superuser", response.data)
        self.assertFalse(response.data["is_superuser"])


class ValidationTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="admin2", email="admin2@example.com", password="AdminPass123!"
        )
        self.client.force_authenticate(user=self.admin)

    def test_course_semester_validation(self):
        payload = {
            "codigo_curso": "PHY200",
            "nombre_curso": "Physics",
            "year_curso": 2026,
            "semestre_curso": 3,
            "creditos_curso": 4,
            "id_tutor": None,
            "book_precio": "20.00",
            "examen_costo": "10.00",
        }
        response = self.client.post(reverse("cursos-list"), payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("semestre_curso", response.data)

class TutorProfileTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="admin3", email="admin3@example.com", password="AdminPass123!"
        )
        self.tutor_user = User.objects.create_user(
            username="tutor_me", email="tutor_me@example.com", password="TutorPass123!"
        )
        self.tutor = Tutor.objects.create(
            first_name="Ana",
            last_name="Lopez",
            correo_tutor="ana@example.com",
            gender="F",
            user=self.tutor_user,
            is_active=True,
        )

    def test_tutor_me_get(self):
        self.client.force_authenticate(user=self.tutor_user)
        response = self.client.get(reverse("tutors-me"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["correo_tutor"], "ana@example.com")
        self.assertEqual(response.data["username"], "tutor_me")
        self.assertEqual(response.data["user_email"], "tutor_me@example.com")

    def test_tutor_me_patch_updates_profile_but_not_status(self):
        self.client.force_authenticate(user=self.tutor_user)
        response = self.client.patch(
            reverse("tutors-me"),
            {"first_name": "Ana Maria", "correo_tutor": "nuevo@example.com", "is_active": False},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("is_active", response.data)

        ok = self.client.patch(
            reverse("tutors-me"),
            {"first_name": "Ana Maria", "correo_tutor": "nuevo@example.com", "gender": "F"},
            format="json",
        )
        self.assertEqual(ok.status_code, status.HTTP_200_OK)
        self.tutor.refresh_from_db()
        self.assertEqual(self.tutor.first_name, "Ana Maria")
        self.assertEqual(self.tutor.correo_tutor, "nuevo@example.com")
        self.assertTrue(self.tutor.is_active)

    def test_tutor_me_requires_tutor_profile(self):
        no_profile = User.objects.create_user(
            username="noprof", email="noprof@example.com", password="TutorPass123!"
        )
        self.client.force_authenticate(user=no_profile)
        response = self.client.get(reverse("tutors-me"))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class SerializerShapeTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="admin4", email="admin4@example.com", password="AdminPass123!"
        )
        self.student_user = User.objects.create_user(
            username="std_shape", email="std_shape@example.com", password="StudentPass123!"
        )
        self.tutor_user = User.objects.create_user(
            username="tutor_shape", email="tutor_shape@example.com", password="TutorPass123!"
        )
        self.student = Student.objects.create(
            first_name="Stu", last_name="Shape", correo_std="stu@example.com", user=self.student_user
        )
        self.tutor = Tutor.objects.create(
            first_name="Tut", last_name="Shape", user=self.tutor_user
        )
        self.curso = Curso.objects.create(
            codigo_curso="ENG101",
            nombre_curso="English",
            year_curso=2026,
            semestre_curso=1,
            creditos_curso=3,
            id_tutor=self.tutor,
        )
        self.matricula = Matricula.objects.create(
            id_std=self.student, id_curso=self.curso, semestre=1, estado="ACTIVA"
        )
        self.nota = Nota.objects.create(
            id_matricula=self.matricula, parcial_1=80, parcial_2=90, examen_final=100
        )

    def test_matricula_and_nota_expose_tutor_fields(self):
        self.client.force_authenticate(user=self.admin)
        m = self.client.get(reverse("matriculas-detail", args=[self.matricula.id_matricula]))
        self.assertEqual(m.status_code, status.HTTP_200_OK)
        self.assertEqual(m.data["estudiante_correo"], "stu@example.com")
        self.assertEqual(m.data["curso_codigo"], "ENG101")
        self.assertEqual(m.data["curso_year"], 2026)

        n = self.client.get(reverse("nota-detail", args=[self.nota.id_nota]))
        self.assertEqual(n.status_code, status.HTTP_200_OK)
        self.assertEqual(n.data["nombre_curso"], "English")
        self.assertEqual(n.data["id_curso"], self.curso.id_curso)
        self.assertEqual(n.data["promedio"], 90.0)
