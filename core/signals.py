"""Admin-visible data that Django generates in English.

Permission names are stored as rows ("Can add user"), not catalog strings:
`create_permissions` formats them with a hardcoded English `"Can %s %s"` and the
model's *raw* name. It runs under `@no_translations`, so even the content-type
name is stored in English on a fresh database. A `post_migrate` pass rebuilds
them from the model's lazy `verbose_name` (translated here), including the ones
created by future migrations. Custom permission names are left alone.
"""

from django.apps import apps
from django.conf import settings
from django.db.models.signals import post_migrate
from django.utils import translation

ACTIONS = {
    "Can add": "Puede añadir",
    "Can change": "Puede cambiar",
    "Can delete": "Puede eliminar",
    "Can view": "Puede ver",
    "Puede añadir": "Puede añadir",
    "Puede cambiar": "Puede cambiar",
    "Puede eliminar": "Puede eliminar",
    "Puede ver": "Puede ver",
}


def translate_permission_names(sender, **kwargs):
    Permission = apps.get_model("auth", "Permission")
    with translation.override(settings.LANGUAGE_CODE):
        for permission in Permission.objects.select_related("content_type"):
            for prefix, spanish in ACTIONS.items():
                if permission.name.startswith(f"{prefix} "):
                    model = permission.content_type.model_class()
                    noun = model._meta.verbose_name if model else permission.content_type.name
                    name = f"{spanish} {noun}"
                    if name != permission.name:
                        permission.name = name
                        permission.save(update_fields=["name"])
                    break


def connect(sender):
    post_migrate.connect(
        translate_permission_names,
        sender=sender,
        dispatch_uid="core.translate_permission_names",
    )
