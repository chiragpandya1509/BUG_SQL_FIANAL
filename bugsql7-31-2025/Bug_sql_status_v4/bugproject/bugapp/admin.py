from django.contrib import admin

# Register your models here.
from .models import RoleHierarchy,UserRole, Company, Department, Position, Bug , Project, ProjectUser

admin.site.register(RoleHierarchy)
admin.site.register(UserRole)
admin.site.register(Company)
admin.site.register(Department)
admin.site.register(Position)
admin.site.register(Bug)
admin.site.register(Project)
admin.site.register(ProjectUser)