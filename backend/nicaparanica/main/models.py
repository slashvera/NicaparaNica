from django.db import models
from django.utils import timezone
from django.contrib.auth.models import User  # importamos el usuario nativo de Django


# ======================= Soft delete helpers
class SoftDeleteQuerySet(models.QuerySet):
    """QuerySet que oculta las filas eliminadas y permite restaurarlas."""

    def alive(self):
        return self.filter(deleted_at__isnull=True)

    def dead(self):
        return self.filter(deleted_at__isnull=False)

    def delete(self):
        """Baja lógica: marca las filas en lugar de borrarlas de la base."""
        return super().update(deleted_at=timezone.now())

    def hard_delete(self):
        return super().delete()


class SoftDeleteManager(models.Manager.from_queryset(SoftDeleteQuerySet)):
    """Manager por defecto: solo filas que no fueron dadas de baja."""

    use_in_migrations = False

    def get_queryset(self):
        return super().get_queryset().alive()


class AllObjectsManager(models.Manager.from_queryset(SoftDeleteQuerySet)):
    """Manager de auditoría: todas las filas, incluidas las dadas de baja."""

    use_in_migrations = False


class SoftDeleteModel(models.Model):
    """Modelo base que marca `deleted_at` en lugar de borrar registros."""

    deleted_at = models.DateTimeField("eliminado el", null=True, blank=True, db_index=True)
    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        abstract = True

    @property
    def is_deleted(self):
        return self.deleted_at is not None

    def delete(self, using=None, keep_parents=False):
        if self.deleted_at is None:
            self.deleted_at = timezone.now()
            self.save(using=using, update_fields=["deleted_at"])

    def restore(self):
        if self.deleted_at is not None:
            self.deleted_at = None
            self.save(update_fields=["deleted_at"])

    def hard_delete(self, using=None, keep_parents=False):
        return super().delete(using=using, keep_parents=keep_parents)


#1. Modelo Estudiante : Vinculado a auth_user
class Student(SoftDeleteModel):

    gender_choices = [
        ('M','Male'),
        ('F','Female'),
        ('O','Other'),
    ]
    id_std = models.AutoField(primary_key=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    correo_std = models.EmailField(max_length=150, blank=True, null=True)
    fecha_nac = models.DateField(blank=True, null=True)
    city_std = models.CharField(max_length=100, blank=True, null=True)
    is_active = models.BooleanField(default=True)

    gender = models.CharField(
        max_length=1, choices=gender_choices,
        default='O'
    )
    #Esta es la conexion con el usuario nativo de Django
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='student_profile')

    class Meta:
        db_table = 'student'
        base_manager_name = 'all_objects'

    def __str__(self):
        return f"{self.first_name} {self.last_name}"

    def delete(self, using=None, keep_parents=False):
        # Cascada lógica: las matrículas y notas del estudiante también quedan dadas de baja.
        if self.deleted_at is None:
            for matricula in Matricula.objects.filter(id_std=self):
                matricula.delete()
        super().delete(using=using, keep_parents=keep_parents)


#=========================== 2. Modelo tutor : Vinculado a auth_user
class Tutor(SoftDeleteModel):
    
    gender_choices = [
        ('M','Male'),
        ('F','Female'),
        ('O','Other'),
    ]
     
    id_tutor = models.AutoField(primary_key=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    correo_tutor = models.EmailField(max_length=150, blank=True, null=True)
    is_active = models.BooleanField(default=True)
    
    gender = models.CharField(
        max_length=1, choices=gender_choices,
        default='O'
    )

    #Esta es la conexion con el usuario nativo de Django
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='tutor_profile')

    class Meta:
        db_table = 'tutor'
        base_manager_name = 'all_objects'
    
    def __str__(self):
        return f"{self.first_name} {self.last_name}"


#=========================== 3. Modelo Curso
class Curso(SoftDeleteModel):
    id_curso = models.AutoField(primary_key=True)
    codigo_curso = models.CharField(max_length=20)
    nombre_curso = models.CharField(max_length=100)
    year_curso = models.IntegerField()
    semestre_curso = models.IntegerField()
    creditos_curso = models.IntegerField()
    id_tutor = models.ForeignKey(Tutor, on_delete=models.SET_NULL, db_column='id_tutor', null=True)
    book_precio = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    examen_costo = models.DecimalField(max_digits=10, decimal_places=2, null=True)

    class Meta:
        db_table = 'curso'
        base_manager_name = 'all_objects'
    
    def __str__(self):
        return f"{self.nombre_curso} "

    def delete(self, using=None, keep_parents=False):
        # Cascada lógica: las matrículas y notas del curso también quedan dadas de baja.
        if self.deleted_at is None:
            for matricula in Matricula.objects.filter(id_curso=self):
                matricula.delete()
        super().delete(using=using, keep_parents=keep_parents)


#======================= 4. Matricula Modelo
class Matricula(SoftDeleteModel):
    estado_choices = [
        ('ACTIVA', 'Activa'),
        ('INACTIVA', 'Inactiva'),
    ]

    id_matricula = models.AutoField(primary_key=True)
    id_std = models.ForeignKey(Student, on_delete=models.RESTRICT, db_column='id_std')
    id_curso = models.ForeignKey(Curso, on_delete=models.RESTRICT, db_column='id_curso')
    fecha_matricula = models.DateField(auto_now_add=True)
    semestre = models.IntegerField()
    estado = models.CharField(max_length=20, choices=estado_choices, default='ACTIVA')

    class Meta:
        db_table = 'matricula'
        base_manager_name = 'all_objects'

    def __str__(self):
        return f"Matricula {self.id_matricula} - Curso {self.id_curso}"

    def delete(self, using=None, keep_parents=False):
        # Cascada lógica: las notas de la matrícula también quedan dadas de baja.
        if self.deleted_at is None:
            Nota.objects.filter(id_matricula=self).delete()
        super().delete(using=using, keep_parents=keep_parents)


#======================= 5. Notas Modelo
class Nota(SoftDeleteModel):
    id_nota = models.AutoField(primary_key=True)
    id_matricula = models.ForeignKey(Matricula, on_delete=models.CASCADE, db_column='id_matricula')
    parcial_1 = models.DecimalField(max_digits=5, decimal_places=2, null=True)
    parcial_2 = models.DecimalField(max_digits=5, decimal_places=2, null=True)
    examen_final = models.DecimalField(max_digits=5, decimal_places=2, null=True)
    
    class Meta:
        db_table = 'nota'
        base_manager_name = 'all_objects'
