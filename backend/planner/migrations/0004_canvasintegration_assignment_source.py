from django.db import migrations, models
import django.db.models.deletion
from django.conf import settings


class Migration(migrations.Migration):
    dependencies = [("planner", "0003_syllabusdocument")]

    operations = [
        migrations.AddField(
            model_name="assignment", name="source", field=models.CharField(default="manual", max_length=32)
        ),
        migrations.AddField(
            model_name="assignment", name="external_id", field=models.CharField(blank=True, default="", max_length=128)
        ),
        migrations.CreateModel(
            name="CanvasIntegration",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("base_url", models.URLField(default="https://canvas.instructure.com")),
                ("api_token", models.CharField(max_length=255)),
                ("connected_at", models.DateTimeField(auto_now=True)),
                ("user", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
            ],
        ),
    ]
