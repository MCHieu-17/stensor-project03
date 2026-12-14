"""Create the ``dept:<slug>:<role>`` groups for departments that already exist."""

from django.db import migrations

ROLES = ("member", "reviewer")


def create_groups(apps, schema_editor):
    Department = apps.get_model("org", "Department")
    Group = apps.get_model("auth", "Group")
    for slug in Department.objects.values_list("slug", flat=True):
        for role in ROLES:
            Group.objects.get_or_create(name=f"dept:{slug}:{role}")


class Migration(migrations.Migration):
    dependencies = [
        ("org", "0001_initial"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [migrations.RunPython(create_groups, migrations.RunPython.noop)]
