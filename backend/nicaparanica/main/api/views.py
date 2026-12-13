from rest_framework import viewsets, status
from rest_framework.permissions import IsAuthenticated
from main.models import Student, Tutor, Curso, Matricula, Nota
from .serializer import StudentSerializer, TutorSerializer, CursoSerializer, MatriculaSerializer, NotaSerializer, UserSerializer, MytokenObtainPairSerializer #importamos los Serializers
from django.contrib.auth.models import User #importacion del modelo de usuario
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework.exceptions import PermissionDenied
from rest_framework.decorators import action
from rest_framework.response import Response
from .permissions import IsOwnerOrAdmin, IsAdminOrReadOnly
#¿Qué es ModelViewSet?
#Un ModelViewSet es una clase proporcionada por Django REST Framework que combina la funcionalidad de un ViewSet con la de un modelo específico. Permite crear automáticamente vistas para operaciones CRUD (Crear, Leer, Actualizar, Eliminar) basadas en un modelo de Django, simplificando el proceso de crear APIs RESTful.

TRUTHY = ("1", "true", "yes", "si", "sí")


def is_admin(user):
    return bool(user and (user.is_staff or user.is_superuser))


class SoftDeleteViewSetMixin:
    """Expone baja lógica, restauración y auditoría de registros eliminados."""

    soft_delete_model = None

    def include_deleted(self):
        return is_admin(self.request.user) and (
            self.request.query_params.get("include_deleted", "").lower() in TRUTHY
        )

    def get_base_queryset(self):
        if self.include_deleted():
            return self.soft_delete_model.all_objects.all()
        return self.soft_delete_model.objects.all()

    @action(detail=True, methods=["post"])
    def restore(self, request, pk=None):
        if not is_admin(request.user):
            raise PermissionDenied("Solo los administradores pueden restaurar registros.")

        instance = self.soft_delete_model.all_objects.filter(pk=pk).first()
        if instance is None:
            return Response({"detail": "Registro no encontrado."}, status=status.HTTP_404_NOT_FOUND)
        if instance.deleted_at is None:
            return Response(
                {"detail": "El registro no está dado de baja."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        instance.restore()
        return Response(self.get_serializer(instance).data)


class MyTokenObtainPairView(TokenObtainPairView):
    serializer_class = MytokenObtainPairSerializer


class RegisterUserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        # Superusers see all users, others only see themselves
        if self.request.user.is_superuser:
            return User.objects.all()
        return User.objects.filter(id=self.request.user.id)

    def perform_create(self, serializer):
        if not self.request.user.is_superuser:
            raise PermissionDenied("Solo los administradores pueden crear usuarios.")
        serializer.save()

    def destroy(self, request, *args, **kwargs):
        # Los usuarios no se borran: se desactivan (auth_user es una tabla de Django).
        if not request.user.is_superuser:
            raise PermissionDenied("Solo los administradores pueden desactivar usuarios.")

        instance = self.get_object()
        if instance.pk == request.user.pk:
            raise PermissionDenied("No puedes desactivar tu propia cuenta.")

        instance.is_active = False
        instance.save(update_fields=["is_active"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class StudentViewSet(SoftDeleteViewSetMixin, viewsets.ModelViewSet):
    serializer_class = StudentSerializer
    permission_classes = [IsAuthenticated, IsOwnerOrAdmin]
    soft_delete_model = Student

    def get_queryset(self):
        user = self.request.user
        queryset = self.get_base_queryset()
        if is_admin(user):
            return queryset
        if hasattr(user, "student_profile"):
            return queryset.filter(pk=user.student_profile.pk)
        return Student.objects.none()

    def perform_create(self, serializer):
        user = self.request.user
        if not is_admin(user):
            raise PermissionDenied("Solo los administradores pueden crear estudiantes.")
        serializer.save()

    @action(detail=False, methods=["get", "patch", "put"])
    def me(self, request):
        if not hasattr(request.user, "student_profile"):
            return Response({"detail": "No es estudiante"}, status=404)

        student = request.user.student_profile
        partial = request.method == "PATCH"
        if request.method in ("PATCH", "PUT"):
            serializer = self.get_serializer(student, data=request.data, partial=partial)
            serializer.is_valid(raise_exception=True)
            serializer.save()
        else:
            serializer = self.get_serializer(student)
        return Response(serializer.data)


class TutorViewSet(SoftDeleteViewSetMixin, viewsets.ModelViewSet):
    serializer_class = TutorSerializer
    permission_classes = [IsAuthenticated, IsOwnerOrAdmin]
    soft_delete_model = Tutor

    def get_queryset(self):
        user = self.request.user
        queryset = self.get_base_queryset()
        if is_admin(user):
            return queryset
        if hasattr(user, "tutor_profile"):
            return queryset.filter(pk=user.tutor_profile.pk)
        return Tutor.objects.none()

    def perform_create(self, serializer):
        user = self.request.user
        if not is_admin(user):
            raise PermissionDenied("Solo los administradores pueden crear tutores.")
        serializer.save()

    @action(detail=False, methods=["get", "patch", "put"])
    def me(self, request):
        if not hasattr(request.user, "tutor_profile"):
            return Response({"detail": "No es tutor"}, status=404)

        tutor = request.user.tutor_profile
        partial = request.method == "PATCH"
        if request.method in ("PATCH", "PUT"):
            serializer = self.get_serializer(tutor, data=request.data, partial=partial)
            serializer.is_valid(raise_exception=True)
            serializer.save()
        else:
            serializer = self.get_serializer(tutor)
        return Response(serializer.data)


class CursoViewSet(SoftDeleteViewSetMixin, viewsets.ModelViewSet):
    serializer_class = CursoSerializer
    permission_classes = [IsAuthenticated, IsAdminOrReadOnly]
    soft_delete_model = Curso

    def get_queryset(self):
        user = self.request.user
        queryset = self.get_base_queryset()
        if is_admin(user):
            return queryset
        if hasattr(user, "tutor_profile"):
            return queryset.filter(id_tutor=user.tutor_profile)
        return queryset


class MatriculaViewSet(SoftDeleteViewSetMixin, viewsets.ModelViewSet):
    serializer_class = MatriculaSerializer
    permission_classes = [IsAuthenticated]
    soft_delete_model = Matricula
    # Sin DELETE: dar de baja es cambiar `estado` a INACTIVA.
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def get_queryset(self):
        user = self.request.user
        queryset = self.get_base_queryset()
        if is_admin(user):
            return queryset
        if hasattr(user, "student_profile"):
            return queryset.filter(id_std=user.student_profile)
        if hasattr(user, "tutor_profile"):
            return queryset.filter(id_curso__id_tutor=user.tutor_profile)
        return Matricula.objects.none()

    def _effective_student(self, validated_data):
        user = self.request.user
        if is_admin(user):
            return validated_data.get("id_std")
        return getattr(user, "student_profile", None)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        student = self._effective_student(serializer.validated_data)
        curso = serializer.validated_data.get("id_curso")
        semestre = serializer.validated_data.get("semestre")

        # Si ya existe una matrícula inactiva para el mismo curso y semestre,
        # se reactive en lugar de duplicar el registro.
        existing = None
        if student and curso and semestre:
            existing = Matricula.objects.filter(
                id_std=student, id_curso=curso, semestre=semestre, estado="INACTIVA"
            ).first()

        if existing is not None:
            existing.estado = "ACTIVA"
            existing.save(update_fields=["estado"])
            return Response(self.get_serializer(existing).data)

        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)

    def perform_create(self, serializer):
        user = self.request.user
        if is_admin(user):
            serializer.save()
            return
        if hasattr(user, "student_profile"):
            serializer.save(id_std=user.student_profile)
            return
        raise PermissionDenied("No tienes permisos para crear matrículas.")

    def perform_update(self, serializer):
        # Solo los administradores pueden dar de alta o de baja una matrícula.
        if not is_admin(self.request.user):
            raise PermissionDenied("Solo los administradores pueden cambiar el estado de una matrícula.")
        serializer.save()


class NotaViewSet(SoftDeleteViewSetMixin, viewsets.ModelViewSet):
    serializer_class = NotaSerializer
    permission_classes = [IsAuthenticated]
    soft_delete_model = Nota
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def get_queryset(self):
        user = self.request.user
        queryset = self.get_base_queryset()
        if is_admin(user):
            return queryset
        if hasattr(user, "student_profile"):
            return queryset.filter(id_matricula__id_std=user.student_profile)
        if hasattr(user, "tutor_profile"):
            return queryset.filter(id_matricula__id_curso__id_tutor=user.tutor_profile)
        return Nota.objects.none()

    def perform_create(self, serializer):
        user = self.request.user
        if is_admin(user):
            serializer.save()
            return

        matricula = serializer.validated_data.get("id_matricula")
        if hasattr(user, "tutor_profile") and matricula and matricula.id_curso.id_tutor_id == user.tutor_profile.id_tutor:
            serializer.save()
            return

        raise PermissionDenied("No tienes permisos para crear notas para esta matrícula.")

    def perform_update(self, serializer):
        user = self.request.user
        if is_admin(user):
            serializer.save()
            return

        matricula = serializer.instance.id_matricula
        if hasattr(user, "tutor_profile") and matricula and matricula.id_curso.id_tutor_id == user.tutor_profile.id_tutor:
            serializer.save()
            return

        raise PermissionDenied("No tienes permisos para editar esta nota.")

    @action(detail=True, methods=["post"])
    def anular(self, request, pk=None):
        """Anula una nota (baja lógica). Solo administradores."""
        if not is_admin(request.user):
            raise PermissionDenied("Solo los administradores pueden anular notas.")

        instance = self.soft_delete_model.all_objects.filter(pk=pk).first()
        if instance is None:
            return Response({"detail": "Nota no encontrada."}, status=status.HTTP_404_NOT_FOUND)
        if instance.deleted_at is not None:
            return Response(
                {"detail": "La nota ya está anulada."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        instance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
