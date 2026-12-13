from rest_framework import serializers
from main.models import Student, Tutor, Curso, Matricula, Nota
from django.contrib.auth.models import User
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

class MytokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['username'] = user.username
        group = user.groups.first()
        token['role'] = group.name if group else 'No Role'
        token['is_superuser'] = user.is_superuser
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data['id'] = self.user.id
        data['username'] = self.user.username
        group = self.user.groups.first()
        data['role'] = group.name if group else 'No Role'
        data['is_superuser'] = self.user.is_superuser
        return data

class UserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, min_length=8, allow_blank=False)
    confirm_password = serializers.CharField(write_only=True, required=False, allow_blank=False)

    class Meta:
        model = User
        fields = ['id', 'username', 'password', 'confirm_password', 'email', 'is_active']
        extra_kwargs = {
            'password': {'write_only': True},
            'confirm_password': {'write_only': True}
        }

    def validate(self, data):
        password = data.get('password')
        confirm = data.get('confirm_password')

        # On create, password is required
        if self.instance is None and not password:
            raise serializers.ValidationError({"password": "La contraseña es obligatoria."})

        # If either password field is provided, require both and match
        if password or confirm:
            if not password or not confirm:
                raise serializers.ValidationError({"confirm_password": "Debes confirmar la contraseña."})
            if password != confirm:
                raise serializers.ValidationError({"password": "Las contraseñas no coinciden."})

        return data

    def create(self, validated_data):
        validated_data.pop('confirm_password', None)
        user = User.objects.create_user(**validated_data)
        return user

    def update(self, instance, validated_data):
        validated_data.pop('confirm_password', None)
        password = validated_data.pop('password', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if password:
            instance.set_password(password)
        instance.save()
        return instance

class StudentSerializer(serializers.ModelSerializer):
    # Exponemos también el email del usuario vinculado
    user_email = serializers.EmailField(source="user.email", read_only=True)
    username = serializers.CharField(source="user.username", read_only=True)
    # Añadimos este campo para obtener el texto legible
    gender_display = serializers.CharField(source="get_gender_display", read_only=True)

    class Meta:
        model = Student
        fields = [
            "id_std",
            "first_name",
            "last_name",
            "correo_std",   # correo guardado en el modelo Student
            "user_email",   # correo del auth_user vinculado
            "username",
            "fecha_nac",
            "city_std",
            "gender",
            "gender_display",
            "is_active",
            "user",         #importante para vincular al usuario
            "deleted_at",
        ]
        read_only_fields = ["deleted_at"]

    def validate_is_active(self, value):
        request = self.context.get('request')
        if request and not (request.user.is_staff or request.user.is_superuser):
            if self.instance and value != self.instance.is_active:
                raise serializers.ValidationError('No tienes permisos para cambiar tu estado.')
        return value

    def validate_user(self, value):
        request = self.context.get('request')
        if request and not (request.user.is_staff or request.user.is_superuser):
            if self.instance and value != self.instance.user:
                raise serializers.ValidationError('No tienes permisos para cambiar la cuenta vinculada.')
        return value

class TutorSerializer(serializers.ModelSerializer):
    gender_display = serializers.CharField(source='get_gender_display', read_only=True)
    user_email = serializers.EmailField(source='user.email', read_only=True)
    username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = Tutor
        fields = [
            'id_tutor',
            'first_name',
            'last_name',
            'correo_tutor',
            'gender',
            'gender_display',
            'is_active',
            'user',
            'user_email',
            'username',
            'deleted_at',
        ]
        read_only_fields = ['deleted_at']

    def validate_is_active(self, value):
        request = self.context.get('request')
        if request and not (request.user.is_staff or request.user.is_superuser):
            if self.instance and value != self.instance.is_active:
                raise serializers.ValidationError('No tienes permisos para cambiar tu estado.')
        return value

    def validate_user(self, value):
        request = self.context.get('request')
        if request and not (request.user.is_staff or request.user.is_superuser):
            if self.instance and value != self.instance.user:
                raise serializers.ValidationError('No tienes permisos para cambiar la cuenta vinculada.')
        return value

class CursoSerializer(serializers.ModelSerializer):
    def validate_year_curso(self, value):
        if value < 2000 or value > 2100:
            raise serializers.ValidationError("El año del curso debe estar entre 2000 y 2100.")
        return value

    def validate_semestre_curso(self, value):
        if value not in (1, 2):
            raise serializers.ValidationError("El semestre del curso debe ser 1 o 2.")
        return value

    def validate_creditos_curso(self, value):
        if value <= 0:
            raise serializers.ValidationError("Los créditos del curso deben ser mayores que cero.")
        return value

    def validate_book_precio(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError("El precio del libro no puede ser negativo.")
        return value

    def validate_examen_costo(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError("El costo del examen no puede ser negativo.")
        return value

    class Meta:
        model = Curso
        fields = '__all__'
        read_only_fields = ['deleted_at']

class MatriculaSerializer(serializers.ModelSerializer):
    estudiante_nombre = serializers.CharField(source="id_std.first_name", read_only=True)
    estudiante_apellido = serializers.CharField(source="id_std.last_name", read_only=True)
    estudiante_correo = serializers.SerializerMethodField()
    nombre_curso = serializers.CharField(source="id_curso.nombre_curso", read_only=True)
    curso_codigo = serializers.CharField(source="id_curso.codigo_curso", read_only=True)
    curso_year = serializers.IntegerField(source="id_curso.year_curso", read_only=True)
    curso_semestre = serializers.IntegerField(source="id_curso.semestre_curso", read_only=True)
    curso_creditos = serializers.IntegerField(source="id_curso.creditos_curso", read_only=True)
    profesor_nombre = serializers.SerializerMethodField()

    def get_profesor_nombre(self, obj):
        if obj.id_curso and obj.id_curso.id_tutor:
            return f"{obj.id_curso.id_tutor.first_name} {obj.id_curso.id_tutor.last_name}"
        return None

    def get_estudiante_correo(self, obj):
        student = obj.id_std
        if not student:
            return None
        return student.correo_std or getattr(student.user, "email", None)

    class Meta:
        model = Matricula
        fields = [
            "id_matricula",
            "id_std",
            "estudiante_nombre",
            "estudiante_apellido",
            "estudiante_correo",
            "id_curso",
            "nombre_curso",
            "curso_codigo",
            "curso_year",
            "curso_semestre",
            "curso_creditos",
            "profesor_nombre",
            "semestre",
            "estado",
            "fecha_matricula",
            "deleted_at",
        ]
        read_only_fields = ["deleted_at"]

    def to_internal_value(self, data):
        # Acepta "Activa"/"activa" y lo normaliza a los valores del contrato.
        if isinstance(data, dict) and data.get("estado") is not None:
            data = data.copy()
            data["estado"] = str(data["estado"]).strip().upper()
        return super().to_internal_value(data)

    def validate_semestre(self, value):
        if value not in (1, 2):
            raise serializers.ValidationError("El semestre de matrícula debe ser 1 o 2.")
        return value

    def validate(self, attrs):
        request = self.context.get("request")
        instance = self.instance

        id_std = attrs.get("id_std", getattr(instance, "id_std", None))
        id_curso = attrs.get("id_curso", getattr(instance, "id_curso", None))
        semestre = attrs.get("semestre", getattr(instance, "semestre", None))

        if request and not (request.user.is_staff or request.user.is_superuser):
            id_std = getattr(request.user, "student_profile", id_std)

        if not (id_std and id_curso and semestre):
            return attrs

        # Solo puede existir una matrícula ACTIVA por estudiante, curso y semestre.
        # Una matrícula dada de baja (INACTIVA) se reactiva en lugar de duplicarse.
        existing = Matricula.objects.filter(
            id_std=id_std, id_curso=id_curso, semestre=semestre, estado="ACTIVA"
        )
        if instance is not None:
            existing = existing.exclude(pk=instance.pk)
        if existing.exists():
            raise serializers.ValidationError(
                "Ya existe una matrícula activa para este estudiante, curso y semestre."
            )
        return attrs

class NotaSerializer(serializers.ModelSerializer):
    id_std = serializers.IntegerField(source="id_matricula.id_std.id_std", read_only=True)
    first_name = serializers.CharField(source="id_matricula.id_std.first_name", read_only=True)
    last_name = serializers.CharField(source="id_matricula.id_std.last_name", read_only=True)
    id_curso = serializers.IntegerField(source="id_matricula.id_curso.id_curso", read_only=True)
    nombre_curso = serializers.CharField(source="id_matricula.id_curso.nombre_curso", read_only=True)
    curso_codigo = serializers.CharField(source="id_matricula.id_curso.codigo_curso", read_only=True)
    semestre = serializers.IntegerField(source="id_matricula.semestre", read_only=True)
    estado = serializers.CharField(source="id_matricula.estado", read_only=True)
    promedio = serializers.SerializerMethodField()

    def get_promedio(self, obj):
        valores = [obj.parcial_1, obj.parcial_2, obj.examen_final]
        notas = [float(v) for v in valores if v is not None]
        if not notas:
            return None
        return round(sum(notas) / len(notas), 2)

    class Meta:
        model = Nota
        fields = [
            "id_nota",
            "id_matricula",
            "id_std",
            "first_name",
            "last_name",
            "id_curso",
            "nombre_curso",
            "curso_codigo",
            "semestre",
            "estado",
            "parcial_1",
            "parcial_2",
            "examen_final",
            "promedio",
            "deleted_at",
        ]
        read_only_fields = ["deleted_at"]

    def validate(self, attrs):
        for field in ("parcial_1", "parcial_2", "examen_final"):
            value = attrs.get(field)
            if value is not None and (value < 0 or value > 100):
                raise serializers.ValidationError({field: "La nota debe estar entre 0 y 100."})
        return attrs