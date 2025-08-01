from django.urls import path
from . import views
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('bugs/', views.bug_list, name='bug_list'),
    path('bugs/add/', views.add_bug, name='add_bug'),
    path('bugs/edit/<int:bug_id>/', views.edit_bug, name='edit_bug'),
    path('bugs/delete/<int:bug_id>/', views.delete_bug, name='delete_bug'),
    path('bugs/visible/', views.bugs_by_hierarchy, name='bugs_by_hierarchy'),
    path('departments/', views.department_list, name='department_list'),
    path('departments/add/', views.add_department, name='add_department'),
    path('positions/', views.position_list, name='position_list'),
    path('positions/add/', views.add_position, name='add_position'),
    path('projects/', views.project_list, name='project_list'),
    path('projects/add/', views.add_project, name='add_project'),
    path('projects/assign-user/', views.assign_user_to_project, name='assign_user_to_project'),
    path('users/', views.user_list, name='user_list'),
    path('users/create/', views.create_user_and_assign_role, name='create_user'),
    path('add-status/', views.add_bug_status, name='add_bug_status'),
    path('status/list/', views.status_list, name='status_list'),
    path('bug/<int:bug_id>/', views.bug_detail, name='bug_detail'),
    path('roles/', views.role_list, name='role_list'),
    path('roles/add/', views.add_role, name='add_role'),
    path('roles/edit/<int:role_id>/', views.edit_role, name='edit_role'),
    
]


urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)