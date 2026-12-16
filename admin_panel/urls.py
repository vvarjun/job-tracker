from django.contrib import admin
from django.urls import path

admin.site.site_header = "Job Tracker Admin"
admin.site.site_title = "Job Tracker Admin"
admin.site.index_title = "Applications, resumes and emails"

# Empty prefix: FastAPI mounts this whole Django app at /admin already.
urlpatterns = [path("", admin.site.urls)]
