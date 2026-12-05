"""Admin-visible data that Django generates in English.

Permission names are stored as rows ("Can add user"), not catalog strings:
`django.contrib.auth.management.create_permissions` formats them with a hardcoded
English `"Can %s %s"` and the model's *raw* (untranslated) name. A `post_migrate`
pass rebuilds them from the translated content-type name, including the ones
created by future migrations. Custom permission names (not matching an action)
are left alone.
"""

from django.apps import apps
from django.db.models.signals import post_migrate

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
    for permission in Permission.objects.select_related("content_type"):
        for prefix, spanish in ACTIONS.items():
            if permission.name.startswith(f"{prefix} "):
                name = f"{spanish} {permission.content_type.name}"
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
