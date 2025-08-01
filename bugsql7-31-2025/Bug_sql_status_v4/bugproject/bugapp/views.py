from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render, redirect
from django.db import connection
from django.contrib import messages
from django.core.files.storage import FileSystemStorage
from django.contrib.auth.models import User
from django.contrib.auth.hashers import make_password
import os
import uuid
from bugapp.utils import get_user_company_id
from django.conf import settings

# Helper function to check if user is company owner
def is_company_owner(user_id, company_id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT 1
            FROM bugapp_userrole ur
            JOIN bugapp_rolehierarchy rh ON ur.role_hierarchy_id = rh.id
            WHERE ur.user_id = %s AND rh.company_id = %s AND rh.name = 'Owner'
        """, [user_id, company_id])
        return cursor.fetchone() is not None

@login_required
def add_role(request):
    user_id = request.user.id
    company_id = get_user_company_id(user_id)

    if not is_company_owner(user_id, company_id):
        messages.error(request, 'Only company owners can add roles.')
        return redirect('role_list')

    with connection.cursor() as cursor:
        # Get existing roles for parent selection
        cursor.execute("""
            SELECT id, name FROM bugapp_rolehierarchy WHERE company_id = %s
        """, [company_id])
        roles = cursor.fetchall()

    if request.method == 'POST':
        name = request.POST.get('name')
        parent_id = request.POST.get('parent_id') or None
        level = int(request.POST.get('level', 0))
        permissions = request.POST.getlist('permissions')

        with connection.cursor() as cursor:
            # Insert role
            cursor.execute("""
                INSERT INTO bugapp_rolehierarchy (name, parent_id, level, company_id)
                VALUES (%s, %s, %s, %s)
                RETURNING id
            """, [name, parent_id, level, company_id])
            role_id = cursor.fetchone()[0]

            # Insert permissions
            for perm in permissions:
                codename = f"can_{perm.lower().replace(' ', '_')}"
                with connection.cursor() as cursor:
                    # Check if permission already exists
                    cursor.execute("""
                        SELECT id FROM bugapp_permission WHERE codename = %s
                    """, [codename])
                    existing_perm = cursor.fetchone()
                    
                    if existing_perm:
                        # Use existing permission
                        perm_id = existing_perm[0]
                    else:
                        # Insert new permission
                        cursor.execute("""
                            INSERT INTO bugapp_permission (role_hierarchy_id, name, codename)
                            VALUES (%s, %s, %s)
                            RETURNING id
                        """, [role_id, perm, codename])
                        perm_id = cursor.fetchone()[0]

        messages.success(request, 'Role added successfully.')
        return redirect('role_list')

    return render(request, 'add_role.html', {
        'roles': roles,
        'available_permissions': [
            'Manage Users', 'Manage Roles', 'Manage Departments', 'Manage Positions',
            'Manage Projects', 'Manage Bugs', 'View All Bugs', 'Edit All Bugs'
        ]
    })

@login_required
def edit_role(request, role_id):
    user_id = request.user.id
    company_id = get_user_company_id(user_id)

    if not is_company_owner(user_id, company_id):
        messages.error(request, 'Only company owners can edit roles.')
        return redirect('role_list')

    with connection.cursor() as cursor:
        # Fetch role details
        cursor.execute("""
            SELECT id, name, parent_id, level
            FROM bugapp_rolehierarchy
            WHERE id = %s AND company_id = %s
        """, [role_id, company_id])
        role = cursor.fetchone()
        if not role:
            return HttpResponse("Role not found", status=404)

        # Fetch existing roles for parent selection
        cursor.execute("""
            SELECT id, name FROM bugapp_rolehierarchy
            WHERE company_id = %s AND id != %s
        """, [company_id, role_id])
        roles = cursor.fetchall()

        # Fetch current permissions
        cursor.execute("""
            SELECT name FROM bugapp_permission WHERE role_hierarchy_id = %s
        """, [role_id])
        current_permissions = [row[0] for row in cursor.fetchall()]

    if request.method == 'POST':
        name = request.POST.get('name')
        parent_id = request.POST.get('parent_id') or None
        level = int(request.POST.get('level', 0))
        permissions = request.POST.getlist('permissions')

        with connection.cursor() as cursor:
            # Update role
            cursor.execute("""
                UPDATE bugapp_rolehierarchy
                SET name = %s, parent_id = %s, level = %s
                WHERE id = %s
            """, [name, parent_id, level, role_id])

            # Delete existing permissions for this role
            cursor.execute("""
                DELETE FROM bugapp_permission WHERE role_hierarchy_id = %s
            """, [role_id])

            # Insert or reuse permissions
            for perm in permissions:
                codename = f"can_{perm.lower().replace(' ', '_')}"
                cursor.execute("""
                    INSERT INTO bugapp_permission (role_hierarchy_id, name, codename)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (role_hierarchy_id, codename) DO NOTHING
                """, [role_id, perm, codename])

        messages.success(request, 'Role updated successfully.')
        return redirect('role_list')

    # Render the edit form for GET request
    return render(request, 'edit_role.html', {
        'role': {
            'id': role[0],
            'name': role[1],
            'parent_id': role[2],
            'level': role[3],
        },
        'roles': roles,
        'current_permissions': current_permissions,
        'available_permissions': [  # ✅ Add this
            'Manage Users', 'Manage Roles', 'Manage Departments', 'Manage Positions',
            'Manage Projects', 'Manage Bugs', 'View All Bugs', 'Edit All Bugs'
        ]
    })


@login_required
def role_list(request):
    user_id = request.user.id
    company_id = get_user_company_id(user_id)

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT rh.id, rh.name, rh.level, p.name AS parent_name
            FROM bugapp_rolehierarchy rh
            LEFT JOIN bugapp_rolehierarchy p ON rh.parent_id = p.id
            WHERE rh.company_id = %s
            ORDER BY rh.level, rh.name
        """, [company_id])
        roles = cursor.fetchall()

    return render(request, 'role_list.html', {'roles': roles})

# Existing views (updated for role-based permissions)
# ... (previous imports and code remain unchanged)
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import connection
from django.shortcuts import render, redirect
from django.core.files.storage import FileSystemStorage
import uuid
import os

@login_required
def add_bug(request):
    user_id = request.user.id
    company_id = get_user_company_id(user_id)

    # Check permission
    if not has_permission(user_id, company_id, 'can_manage_bugs'):
        messages.error(request, 'You do not have permission to add bugs.')
        return redirect('bug_list')

    if request.method == 'POST':
        title = request.POST.get('title')
        description = request.POST.get('description')
        severity = request.POST.get('severity')
        assigned_to = request.POST.get('assigned_to') or None
        project_id = request.POST.get('project_id') or None
        assigned_department = request.POST.get('assigned_department') or None
        dev_status_id = request.POST.get('dev_status') or None
        qa_status_id = request.POST.get('qa_status') or None
        general_status_id = request.POST.get('general_status') or None
        module = request.POST.get('module') or None
        submodule = request.POST.get('submodule') or None
        attachment = request.FILES.get('attachment')

        with connection.cursor() as cursor:
            # Insert bug
            cursor.execute("""
                INSERT INTO bugapp_bug (
                    title, description, severity, status, reported_by_id, assigned_to_id, 
                    project_id, assigned_department_id, dev_status_id, qa_status_id, 
                    general_status_id, module, submodule, created_at, updated_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW())
                RETURNING id
            """, [title, description, severity, 'Open', user_id, assigned_to, project_id,
                  assigned_department, dev_status_id, qa_status_id, general_status_id, 
                  module, submodule])
            bug_id = cursor.fetchone()[0]

            # Handle attachment if provided
            if attachment:
                fs = FileSystemStorage()
                ext = os.path.splitext(attachment.name)[1]
                unique_filename = f"{uuid.uuid4()}{ext}"
                filename = fs.save(f'bug_attachments/{unique_filename}', attachment)
                cursor.execute("""
                    INSERT INTO bugapp_bughistory (bug_id, user_id, field_name, old_value, new_value, changed_at)
                    VALUES (%s, %s, %s, %s, %s, NOW())
                """, [bug_id, user_id, 'attachment', None, attachment.name])
                cursor.execute("""
                    INSERT INTO bugapp_bugattachment (bug_id, file, uploaded_by_id, uploaded_at)
                    VALUES (%s, %s, %s, NOW())
                """, [bug_id, filename, user_id])

        messages.success(request, 'Bug added successfully.')
        return redirect('bug_list')

    with connection.cursor() as cursor:
        # Fetch users in the company (you can restrict to project members if needed)
        cursor.execute("""
            SELECT u.id, u.username 
            FROM auth_user u
            JOIN bugapp_userrole ur ON u.id = ur.user_id
            JOIN bugapp_rolehierarchy rh ON ur.role_hierarchy_id = rh.id
            WHERE rh.company_id = %s
        """, [company_id])
        users = cursor.fetchall()

        # Fetch projects user is part of (creator or member)
        cursor.execute("""
            SELECT DISTINCT p.id, p.name
            FROM bugapp_project p
            LEFT JOIN bugapp_projectuser pu ON p.id = pu.project_id
            WHERE pu.user_id = %s OR p.created_by_id = %s
        """, [user_id, user_id])
        projects = cursor.fetchall()

        # Fetch departments in the company
        cursor.execute("""
            SELECT id, name FROM bugapp_department
            WHERE company_id = %s
        """, [company_id])
        departments = cursor.fetchall()

        # Fetch all statuses (dev, qa, general) for the company
        cursor.execute("""
            SELECT id, name FROM bugapp_bugstatus
            WHERE company_id = %s AND category = 'dev'
        """, [company_id])
        dev_statuses = cursor.fetchall()

        cursor.execute("""
            SELECT id, name FROM bugapp_bugstatus
            WHERE company_id = %s AND category = 'qa'
        """, [company_id])
        qa_statuses = cursor.fetchall()

        cursor.execute("""
            SELECT id, name FROM bugapp_bugstatus
            WHERE company_id = %s AND category = 'general'
        """, [company_id])
        general_statuses = cursor.fetchall()

    return render(request, 'add_bug.html', {
        'users': users,
        'projects': projects,
        'departments': departments,
        'dev_statuses': dev_statuses,
        'qa_statuses': qa_statuses,
        'general_statuses': general_statuses,
    })
# ... (rest of the views.py file remains unchanged)

@login_required
def bug_detail(request, bug_id):
    user_id = request.user.id
    company_id = get_user_company_id(user_id)

    # Check permission
    if not (has_permission(user_id, company_id, 'can_view_all_bugs') or
            is_bug_assigned_to_user(user_id, bug_id) or
            is_company_owner(user_id, company_id)):
        messages.error(request, 'You do not have permission to view this bug.')
        return redirect('bug_list')

    with connection.cursor() as cursor:
        # Get full bug details
        cursor.execute("""
            SELECT 
                b.id, b.title, b.description, b.comment, b.severity, b.status, 
                u1.username AS reported_by, u2.username AS assigned_to, 
                d.name AS department, p.name AS project, 
                ds.name AS dev_status, qs.name AS qa_status, 
                b.module, b.submodule, 
                b.created_at, b.updated_at,
                b.dev_status_id, b.qa_status_id
            FROM bugapp_bug b
            LEFT JOIN auth_user u1 ON b.reported_by_id = u1.id
            LEFT JOIN auth_user u2 ON b.assigned_to_id = u2.id
            LEFT JOIN bugapp_department d ON b.assigned_department_id = d.id
            LEFT JOIN bugapp_project p ON b.project_id = p.id
            LEFT JOIN bugapp_bugstatus ds ON b.dev_status_id = ds.id
            LEFT JOIN bugapp_bugstatus qs ON b.qa_status_id = qs.id
            WHERE b.id = %s
        """, [bug_id])
        bug = cursor.fetchone()

        if not bug:
            return HttpResponse("Bug not found", status=404)

        # Get current company from department
        cursor.execute("""
            SELECT company_id FROM bugapp_department d
            JOIN bugapp_bug b ON b.assigned_department_id = d.id
            WHERE b.id = %s
        """, [bug_id])
        company_id_row = cursor.fetchone()
        company_id = company_id_row[0] if company_id_row else None

        # Dev Status choices
        cursor.execute("SELECT id, name FROM bugapp_bugstatus WHERE company_id = %s AND category = 'dev'", [company_id])
        dev_statuses = cursor.fetchall()

        # QA Status choices
        cursor.execute("SELECT id, name FROM bugapp_bugstatus WHERE company_id = %s AND category = 'qa'", [company_id])
        qa_statuses = cursor.fetchall()

        # Fetch comments
        cursor.execute("""
            SELECT c.id, c.comment, c.created_at, u.username
            FROM bugapp_bugcomment c
            JOIN auth_user u ON c.user_id = u.id
            WHERE c.bug_id = %s
            ORDER BY c.created_at
        """, [bug_id])
        comments = cursor.fetchall()

        # Fetch attachments
        cursor.execute("""
            SELECT a.id, a.file, a.uploaded_at, u.username
            FROM bugapp_bugattachment a
            JOIN auth_user u ON a.uploaded_by_id = u.id
            WHERE a.bug_id = %s
            ORDER BY a.uploaded_at
        """, [bug_id])
        attachments = []
        for attachment in cursor.fetchall():
            file_path = os.path.join(settings.MEDIA_ROOT, attachment[1])
            if os.path.exists(file_path):
                attachments.append(attachment)

        # Fetch history
        cursor.execute("""
            SELECT h.id, h.field_name, h.old_value, h.new_value, h.changed_at, u.username
            FROM bugapp_bughistory h
            JOIN auth_user u ON h.user_id = u.id
            WHERE h.bug_id = %s
            ORDER BY h.changed_at DESC
        """, [bug_id])
        history = cursor.fetchall()

    if request.method == 'POST':
        if "add_comment" in request.POST:
            comment = request.POST.get("new_comment", "").strip()
            if comment:
                with connection.cursor() as cursor:
                    cursor.execute("""
                        INSERT INTO bugapp_bughistory (bug_id, user_id, field_name, old_value, new_value, changed_at)
                        VALUES (%s, %s, %s, %s, %s, NOW())
                    """, [bug_id, user_id, 'comment', None, comment])
                    cursor.execute("""
                        INSERT INTO bugapp_bugcomment (bug_id, user_id, comment, created_at)
                        VALUES (%s, %s, %s, NOW())
                    """, [bug_id, user_id, comment])
                messages.success(request, 'Comment added successfully.')
                return redirect('bug_detail', bug_id=bug_id)
        else:
            # Handle field edits
            if not (has_permission(user_id, company_id, 'can_edit_all_bugs') or
                    is_bug_assigned_to_user(user_id, bug_id) or
                    is_company_owner(user_id, company_id)):
                messages.error(request, 'You do not have permission to edit this bug.')
                return redirect('bug_detail', bug_id=bug_id)

            new_dev_status = request.POST.get('dev_status')
            new_qa_status = request.POST.get('qa_status')
            new_title = request.POST.get('title')
            new_description = request.POST.get('description')
            new_severity = request.POST.get('severity')
            new_status = request.POST.get('status')
            new_module = request.POST.get('module')
            new_submodule = request.POST.get('submodule')

            with connection.cursor() as cursor:
                # Log changes to history
                if new_title and new_title != bug[1]:
                    cursor.execute("""
                        INSERT INTO bugapp_bughistory (bug_id, user_id, field_name, old_value, new_value, changed_at)
                        VALUES (%s, %s, %s, %s, %s, NOW())
                    """, [bug_id, user_id, 'title', bug[1], new_title])
                if new_description and new_description != bug[2]:
                    cursor.execute("""
                        INSERT INTO bugapp_bughistory (bug_id, user_id, field_name, old_value, new_value, changed_at)
                        VALUES (%s, %s, %s, %s, %s, NOW())
                    """, [bug_id, user_id, 'description', bug[2], new_description])
                if new_severity and new_severity != bug[4]:
                    cursor.execute("""
                        INSERT INTO bugapp_bughistory (bug_id, user_id, field_name, old_value, new_value, changed_at)
                        VALUES (%s, %s, %s, %s, %s, NOW())
                    """, [bug_id, user_id, 'severity', bug[4], new_severity])
                if new_status and new_status != bug[5]:
                    cursor.execute("""
                        INSERT INTO bugapp_bughistory (bug_id, user_id, field_name, old_value, new_value, changed_at)
                        VALUES (%s, %s, %s, %s, %s, NOW())
                    """, [bug_id, user_id, 'status', bug[5], new_status])
                if new_module and new_module != bug[12]:
                    cursor.execute("""
                        INSERT INTO bugapp_bughistory (bug_id, user_id, field_name, old_value, new_value, changed_at)
                        VALUES (%s, %s, %s, %s, %s, NOW())
                    """, [bug_id, user_id, 'module', bug[12], new_module])
                if new_submodule and new_submodule != bug[13]:
                    cursor.execute("""
                        INSERT INTO bugapp_bughistory (bug_id, user_id, field_name, old_value, new_value, changed_at)
                        VALUES (%s, %s, %s, %s, %s, NOW())
                    """, [bug_id, user_id, 'submodule', bug[13], new_submodule])

                # Update bug
                cursor.execute("""
                    UPDATE bugapp_bug
                    SET dev_status_id = %s, qa_status_id = %s, title = %s, description = %s,
                        severity = %s, status = %s, module = %s, submodule = %s, updated_at = NOW()
                    WHERE id = %s
                """, [new_dev_status, new_qa_status, new_title, new_description, new_severity,
                      new_status, new_module, new_submodule, bug_id])
                messages.success(request, 'Bug updated successfully.')
                return redirect('bug_detail', bug_id=bug_id)

    return render(request, 'bug_detail.html', {
        'bug': bug,
        'dev_statuses': dev_statuses,
        'qa_statuses': qa_statuses,
        'comments': comments,
        'attachments': attachments,
        'history': history,
        'severity_choices': [('Low', 'Low'), ('Medium', 'Medium'), ('High', 'High'), ('Critical', 'Critical')],
        'status_choices': [('Open', 'Open'), ('In Progress', 'In Progress'), ('Resolved', 'Resolved'), ('Closed', 'Closed')]
    })

@login_required
def edit_bug(request, bug_id):
    user_id = request.user.id
    company_id = get_user_company_id(user_id)

    # Check permission
    if not (has_permission(user_id, company_id, 'can_edit_all_bugs') or
            is_bug_assigned_to_user(user_id, bug_id) or
            is_company_owner(user_id, company_id)):
        messages.error(request, 'You do not have permission to edit this bug.')
        return redirect('bug_list')

    with connection.cursor() as cursor:
        # Fetch bug details
        cursor.execute("""
            SELECT 
                b.id, b.title, b.description, b.comment, b.severity, b.status, 
                u1.username AS reported_by, u2.username AS assigned_to, 
                d.name AS department, p.name AS project, 
                ds.name AS dev_status, qs.name AS qa_status, 
                b.module, b.submodule, 
                b.created_at, b.updated_at,
                b.dev_status_id, b.qa_status_id,
                b.project_id, b.assigned_department_id, b.assigned_to_id
            FROM bugapp_bug b
            LEFT JOIN auth_user u1 ON b.reported_by_id = u1.id
            LEFT JOIN auth_user u2 ON b.assigned_to_id = u2.id
            LEFT JOIN bugapp_department d ON b.assigned_department_id = d.id
            LEFT JOIN bugapp_project p ON b.project_id = p.id
            LEFT JOIN bugapp_bugstatus ds ON b.dev_status_id = ds.id
            LEFT JOIN bugapp_bugstatus qs ON b.qa_status_id = qs.id
            WHERE b.id = %s
        """, [bug_id])
        bug = cursor.fetchone()

        if not bug:
            return HttpResponse("Bug not found", status=404)

        # Users
        cursor.execute("SELECT id, username FROM auth_user")
        users = cursor.fetchall()

        # Projects user is part of
        cursor.execute("""
            SELECT DISTINCT p.id, p.name
            FROM bugapp_project p
            LEFT JOIN bugapp_projectuser pu ON p.id = pu.project_id
            WHERE pu.user_id = %s OR p.created_by_id = %s
        """, [user_id, user_id])
        projects = cursor.fetchall()

        # Departments in company
        cursor.execute("""
            SELECT d.id, d.name
            FROM bugapp_userrole ur
            JOIN bugapp_rolehierarchy rh ON ur.role_hierarchy_id = rh.id
            JOIN bugapp_department d ON rh.company_id = d.company_id
            WHERE ur.user_id = %s
        """, [user_id])
        user_dept = cursor.fetchone()

        if user_dept:
            dept_id = user_dept[0]
            cursor.execute("SELECT company_id FROM bugapp_department WHERE id = %s", [dept_id])
            company_id = cursor.fetchone()[0]

            # Dev Statuses
            cursor.execute("""
                SELECT id, name FROM bugapp_bugstatus
                WHERE company_id = %s AND category = 'dev'
            """, [company_id])
            dev_statuses = cursor.fetchall()

            # QA Statuses
            cursor.execute("""
                SELECT id, name FROM bugapp_bugstatus
                WHERE company_id = %s AND category = 'qa'
            """, [company_id])
            qa_statuses = cursor.fetchall()
        else:
            dev_statuses = qa_statuses = []

    if request.method == 'POST':
        title = request.POST.get('title')
        description = request.POST.get('description')
        severity = request.POST.get('severity')
        status = request.POST.get('status')
        assigned_to = request.POST.get('assigned_to')
        project_id = request.POST.get('project_id')
        assigned_department = request.POST.get('assigned_department')
        dev_status_id = request.POST.get('dev_status')
        qa_status_id = request.POST.get('qa_status')
        module = request.POST.get('module')
        submodule = request.POST.get('submodule')
        attachment = request.FILES.get('attachment')

        with connection.cursor() as cursor:
            # Log changes to history
            if title != bug[1]:
                cursor.execute("""
                    INSERT INTO bugapp_bughistory (bug_id, user_id, field_name, old_value, new_value, changed_at)
                    VALUES (%s, %s, %s, %s, %s, NOW())
                """, [bug_id, user_id, 'title', bug[1], title])
            if description != bug[2]:
                cursor.execute("""
                    INSERT INTO bugapp_bughistory (bug_id, user_id, field_name, old_value, new_value, changed_at)
                    VALUES (%s, %s, %s, %s, %s, NOW())
                """, [bug_id, user_id, 'description', bug[2], description])
            if severity != bug[4]:
                cursor.execute("""
                    INSERT INTO bugapp_bughistory (bug_id, user_id, field_name, old_value, new_value, changed_at)
                    VALUES (%s, %s, %s, %s, %s, NOW())
                """, [bug_id, user_id, 'severity', bug[4], severity])
            if status != bug[5]:
                cursor.execute("""
                    INSERT INTO bugapp_bughistory (bug_id, user_id, field_name, old_value, new_value, changed_at)
                    VALUES (%s, %s, %s, %s, %s, NOW())
                """, [bug_id, user_id, 'status', bug[5], status])
            if assigned_to != str(bug[20]):
                cursor.execute("""
                    SELECT username FROM auth_user WHERE id = %s
                """, [bug[20]])
                old_assigned_to = cursor.fetchone()[0] if cursor.rowcount > 0 else None
                cursor.execute("""
                    SELECT username FROM auth_user WHERE id = %s
                """, [assigned_to])
                new_assigned_to = cursor.fetchone()[0] if cursor.rowcount > 0 else None
                cursor.execute("""
                    INSERT INTO bugapp_bughistory (bug_id, user_id, field_name, old_value, new_value, changed_at)
                    VALUES (%s, %s, %s, %s, %s, NOW())
                """, [bug_id, user_id, 'assigned_to', old_assigned_to, new_assigned_to])
            if project_id != str(bug[18]):
                cursor.execute("""
                    SELECT name FROM bugapp_project WHERE id = %s
                """, [bug[18]])
                old_project = cursor.fetchone()[0] if cursor.rowcount > 0 else None
                cursor.execute("""
                    SELECT name FROM bugapp_project WHERE id = %s
                """, [project_id])
                new_project = cursor.fetchone()[0] if cursor.rowcount > 0 else None
                cursor.execute("""
                    INSERT INTO bugapp_bughistory (bug_id, user_id, field_name, old_value, new_value, changed_at)
                    VALUES (%s, %s, %s, %s, %s, NOW())
                """, [bug_id, user_id, 'project', old_project, new_project])
            if assigned_department != str(bug[19]):
                cursor.execute("""
                    SELECT name FROM bugapp_department WHERE id = %s
                """, [bug[19]])
                old_dept = cursor.fetchone()[0] if cursor.rowcount > 0 else None
                cursor.execute("""
                    SELECT name FROM bugapp_department WHERE id = %s
                """, [assigned_department])
                new_dept = cursor.fetchone()[0] if cursor.rowcount > 0 else None
                cursor.execute("""
                    INSERT INTO bugapp_bughistory (bug_id, user_id, field_name, old_value, new_value, changed_at)
                    VALUES (%s, %s, %s, %s, %s, NOW())
                """, [bug_id, user_id, 'assigned_department', old_dept, new_dept])
            if dev_status_id != str(bug[16]):
                cursor.execute("""
                    SELECT name FROM bugapp_bugstatus WHERE id = %s
                """, [bug[16]])
                old_dev_status = cursor.fetchone()[0] if cursor.rowcount > 0 else None
                cursor.execute("""
                    SELECT name FROM bugapp_bugstatus WHERE id = %s
                """, [dev_status_id])
                new_dev_status = cursor.fetchone()[0] if cursor.rowcount > 0 else None
                cursor.execute("""
                    INSERT INTO bugapp_bughistory (bug_id, user_id, field_name, old_value, new_value, changed_at)
                    VALUES (%s, %s, %s, %s, %s, NOW())
                """, [bug_id, user_id, 'dev_status', old_dev_status, new_dev_status])
            if qa_status_id != str(bug[17]):
                cursor.execute("""
                    SELECT name FROM bugapp_bugstatus WHERE id = %s
                """, [bug[17]])
                old_qa_status = cursor.fetchone()[0] if cursor.rowcount > 0 else None
                cursor.execute("""
                    SELECT name FROM bugapp_bugstatus WHERE id = %s
                """, [qa_status_id])
                new_qa_status = cursor.fetchone()[0] if cursor.rowcount > 0 else None
                cursor.execute("""
                    INSERT INTO bugapp_bughistory (bug_id, user_id, field_name, old_value, new_value, changed_at)
                    VALUES (%s, %s, %s, %s, %s, NOW())
                """, [bug_id, user_id, 'qa_status', old_qa_status, new_qa_status])
            if module != bug[12]:
                cursor.execute("""
                    INSERT INTO bugapp_bughistory (bug_id, user_id, field_name, old_value, new_value, changed_at)
                    VALUES (%s, %s, %s, %s, %s, NOW())
                """, [bug_id, user_id, 'module', bug[12], module])
            if submodule != bug[13]:
                cursor.execute("""
                    INSERT INTO bugapp_bughistory (bug_id, user_id, field_name, old_value, new_value, changed_at)
                    VALUES (%s, %s, %s, %s, %s, NOW())
                """, [bug_id, user_id, 'submodule', bug[13], submodule])
            if attachment:
                cursor.execute("""
                    INSERT INTO bugapp_bughistory (bug_id, user_id, field_name, old_value, new_value, changed_at)
                    VALUES (%s, %s, %s, %s, %s, NOW())
                """, [bug_id, user_id, 'attachment', None, attachment.name])

            # Update bug
            cursor.execute("""
                UPDATE bugapp_bug
                SET title = %s, description = %s, severity = %s, status = %s,
                    assigned_to_id = %s, project_id = %s, assigned_department_id = %s,
                    dev_status_id = %s, qa_status_id = %s, module = %s, submodule = %s,
                    updated_at = NOW()
                WHERE id = %s
            """, [title, description, severity, status, assigned_to, project_id,
                  assigned_department, dev_status_id, qa_status_id, module, submodule, bug_id])

            # Handle attachment if provided
            if attachment:
                fs = FileSystemStorage()
                ext = os.path.splitext(attachment.name)[1]
                unique_filename = f"{uuid.uuid4()}{ext}"
                filename = fs.save(f'bug_attachments/{unique_filename}', attachment)
                cursor.execute("""
                    INSERT INTO bugapp_bugattachment (bug_id, file, uploaded_by_id, uploaded_at)
                    VALUES (%s, %s, %s, NOW())
                """, [bug_id, filename, user_id])

        messages.success(request, 'Bug updated successfully!')
        return redirect('bug_list')

    return render(request, 'edit_bug.html', {
        'bug': bug,
        'users': users,
        'projects': projects,
        'departments': [user_dept] if user_dept else [],
        'dev_statuses': dev_statuses,
        'qa_statuses': qa_statuses,
        'severity_choices': [('Low', 'Low'), ('Medium', 'Medium'), ('High', 'High'), ('Critical', 'Critical')],
        'status_choices': [('Open', 'Open'), ('In Progress', 'In Progress'), ('Resolved', 'Resolved'), ('Closed', 'Closed')]
    })

@login_required
def delete_bug(request, bug_id):
    user_id = request.user.id
    company_id = get_user_company_id(user_id)

    # Check permission
    if not (has_permission(user_id, company_id, 'can_manage_bugs') or
            is_company_owner(user_id, company_id)):
        messages.error(request, 'You do not have permission to delete bugs.')
        return redirect('bug_list')

    with connection.cursor() as cursor:
        cursor.execute("DELETE FROM bugapp_bug WHERE id = %s", [bug_id])
    messages.success(request, 'Bug deleted successfully!')
    return redirect('bug_list')

@login_required
def bugs_by_hierarchy(request):
    user_id = request.user.id
    company_id = get_user_company_id(user_id)

    # Check permission
    if not (has_permission(user_id, company_id, 'can_view_all_bugs') or
            is_company_owner(user_id, company_id)):
        messages.error(request, 'You do not have permission to view all bugs.')
        return redirect('bug_list')

    with connection.cursor() as cursor:
        # Fetch bugs for the company
        cursor.execute("""
            SELECT b.id, b.title, b.status, b.severity, u1.username AS reported_by
            FROM bugapp_bug b
            JOIN auth_user u1 ON b.reported_by_id = u1.id
            JOIN bugapp_userrole ur ON u1.id = ur.user_id
            JOIN bugapp_rolehierarchy rh ON ur.role_hierarchy_id = rh.id
            WHERE rh.company_id = %s
        """, [company_id])
        bugs = cursor.fetchall()

    return render(request, 'bug_list.html', {'bugs': bugs})

@login_required
def add_bug_status(request):
    user_id = request.user.id
    company_id = get_user_company_id(user_id)

    # Check permission
    if not (has_permission(user_id, company_id, 'can_manage_bugs') or
            is_company_owner(user_id, company_id)):
        messages.error(request, 'You do not have permission to add bug statuses.')
        return redirect('status_list')

    if request.method == 'POST':
        name = request.POST.get('name')
        category = request.POST.get('category')

        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO bugapp_bugstatus (company_id, name, category)
                VALUES (%s, %s, %s)
            """, [company_id, name, category])
        messages.success(request, 'Bug status added successfully.')
        return redirect('status_list')

    return render(request, 'add_bug_status.html')

@login_required
def status_list(request):
    user_id = request.user.id
    company_id = get_user_company_id(user_id)

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, name, category
            FROM bugapp_bugstatus
            WHERE company_id = %s
            ORDER BY category, name
        """, [company_id])
        statuses = cursor.fetchall()

    return render(request, 'status_list.html', {'statuses': statuses})

@login_required
def create_user_and_assign_role(request):
    user_id = request.user.id
    company_id = get_user_company_id(user_id)

    # Check permission
    if not (has_permission(user_id, company_id, 'can_manage_users') or
            is_company_owner(user_id, company_id)):
        messages.error(request, 'You do not have permission to create users.')
        return redirect('user_list')

    with connection.cursor() as cursor:
        # Get all roles in this company
        cursor.execute("""
            SELECT id, name
            FROM bugapp_rolehierarchy
            WHERE company_id = %s
        """, [company_id])
        roles = cursor.fetchall()

    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password') or 'default123'
        role_id = request.POST.get('role_id')

        if not role_id:
            messages.error(request, 'Please select a role.')
            return render(request, 'create_user.html', {'roles': roles})

        # Create User
        user = User.objects.create(
            username=username,
            email=email,
            password=make_password(password)
        )

        # Assign Role
        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO bugapp_userrole (user_id, role_hierarchy_id)
                VALUES (%s, %s)
            """, [user.id, role_id])

        messages.success(request, 'User created and assigned to role.')
        return redirect('user_list')

    return render(request, 'create_user.html', {'roles': roles})

@login_required
def user_list(request):
    user_id = request.user.id
    company_id = get_user_company_id(user_id)

    # Check permission
    if not (has_permission(user_id, company_id, 'can_manage_users') or
            is_company_owner(user_id, company_id)):
        messages.error(request, 'You do not have permission to view users.')
        return redirect('bug_list')

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT u.id, u.username, u.email, rh.name AS role_name
            FROM auth_user u
            JOIN bugapp_userrole ur ON u.id = ur.user_id
            JOIN bugapp_rolehierarchy rh ON ur.role_hierarchy_id = rh.id
            WHERE rh.company_id = %s
        """, [company_id])
        users = cursor.fetchall()

    return render(request, 'user_list.html', {'users': users})

@login_required
def add_department(request):
    user_id = request.user.id
    company_id = get_user_company_id(user_id)

    # Check permission
    if not (has_permission(user_id, company_id, 'can_manage_departments') or
            is_company_owner(user_id, company_id)):
        messages.error(request, 'You do not have permission to add departments.')
        return redirect('department_list')

    if not company_id:
        return render(request, 'error.html', {'message': 'No company assigned to your role.'})

    if request.method == 'POST':
        name = request.POST.get('name')
        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO bugapp_department (name, company_id)
                VALUES (%s, %s)
            """, [name, company_id])
        messages.success(request, 'Department added successfully.')
        return redirect('department_list')

    return render(request, 'add_department.html')

@login_required
def department_list(request):
    user_id = request.user.id
    company_id = get_user_company_id(user_id)

    # Check permission
    if not (has_permission(user_id, company_id, 'can_manage_departments') or
            is_company_owner(user_id, company_id)):
        messages.error(request, 'You do not have permission to view departments.')
        return redirect('bug_list')

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, name FROM bugapp_department
            WHERE company_id = %s
        """, [company_id])
        departments = cursor.fetchall()

    return render(request, 'department_list.html', {'departments': departments})

@login_required
def add_position(request):
    user_id = request.user.id
    company_id = get_user_company_id(user_id)

    # Check permission
    if not (has_permission(user_id, company_id, 'can_manage_positions') or
            is_company_owner(user_id, company_id)):
        messages.error(request, 'You do not have permission to add positions.')
        return redirect('position_list')

    if not company_id:
        return render(request, 'error.html', {'message': 'No company assigned to your role.'})

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, name FROM bugapp_department
            WHERE company_id = %s
        """, [company_id])
        departments = cursor.fetchall()

    if request.method == 'POST':
        name = request.POST.get('name')
        department_id = request.POST.get('department_id')

        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO bugapp_position (name, department_id)
                VALUES (%s, %s)
            """, [name, department_id])

        messages.success(request, 'Position added successfully.')
        return redirect('position_list')

    return render(request, 'add_position.html', {'departments': departments})

@login_required
def position_list(request):
    user_id = request.user.id
    company_id = get_user_company_id(user_id)

    # Check permission
    if not (has_permission(user_id, company_id, 'can_manage_positions') or
            is_company_owner(user_id, company_id)):
        messages.error(request, 'You do not have permission to view positions.')
        return redirect('bug_list')

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT pos.id, pos.name, dept.name
            FROM bugapp_position pos
            JOIN bugapp_department dept ON pos.department_id = dept.id
            WHERE dept.company_id = %s
        """, [company_id])
        positions = cursor.fetchall()

    return render(request, 'position_list.html', {'positions': positions})

@login_required
def add_project(request):
    user_id = request.user.id
    company_id = get_user_company_id(user_id)

    # Check permission
    if not (has_permission(user_id, company_id, 'can_manage_projects') or
            is_company_owner(user_id, company_id)):
        messages.error(request, 'You do not have permission to add projects.')
        return redirect('project_list')

    if request.method == 'POST':
        name = request.POST.get('name')
        description = request.POST.get('description')
        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO bugapp_project (name, description, created_by_id, created_at)
                VALUES (%s, %s, %s, NOW())
            """, [name, description, user_id])
        messages.success(request, 'Project added successfully.')
        return redirect('project_list')

    return render(request, 'add_project.html')

@login_required
def project_list(request):
    user_id = request.user.id
    company_id = get_user_company_id(user_id)

    # Check permission
    if not (has_permission(user_id, company_id, 'can_manage_projects') or
            is_company_owner(user_id, company_id)):
        messages.error(request, 'You do not have permission to view projects.')
        return redirect('bug_list')

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT p.id, p.name, p.description, u.username
            FROM bugapp_project p
            JOIN auth_user u ON p.created_by_id = u.id
            WHERE p.created_by_id IN (
                SELECT ur.user_id
                FROM bugapp_userrole ur
                JOIN bugapp_rolehierarchy rh ON ur.role_hierarchy_id = rh.id
                WHERE rh.company_id = %s
            )
        """, [company_id])
        projects = cursor.fetchall()
        print("Projects fetched:", projects)

    return render(request, 'project_list.html', {'projects': projects})

@login_required
def assign_user_to_project(request):
    user_id = request.user.id
    company_id = get_user_company_id(user_id)

    if not (has_permission(user_id, company_id, 'can_manage_projects') or
            is_company_owner(user_id, company_id)):
        messages.error(request, 'You do not have permission to assign users to projects.')
        return redirect('project_list')

    selected_user = request.GET.get('user_id')  # 🔁 for preselection
    assigned_project_ids = []

    with connection.cursor() as cursor:
        # Get users
        cursor.execute("""
            SELECT u.id, u.username
            FROM auth_user u
            JOIN bugapp_userrole ur ON u.id = ur.user_id
            JOIN bugapp_rolehierarchy rh ON ur.role_hierarchy_id = rh.id
            WHERE rh.company_id = %s
        """, [company_id])
        users = cursor.fetchall()

        # Get projects
        cursor.execute("""
            SELECT id, name FROM bugapp_project
            WHERE created_by_id IN (
                SELECT user_id
                FROM bugapp_userrole ur
                JOIN bugapp_rolehierarchy rh ON ur.role_hierarchy_id = rh.id
                WHERE rh.company_id = %s
            )
        """, [company_id])
        projects = cursor.fetchall()

        if selected_user:
            # Get already assigned projects
            cursor.execute("""
                SELECT project_id FROM bugapp_projectuser
                WHERE user_id = %s
            """, [selected_user])
            assigned_project_ids = [row[0] for row in cursor.fetchall()]

    if request.method == 'POST':
        selected_user = request.POST.get('user_id')
        project_ids = request.POST.getlist('project_ids')

        with connection.cursor() as cursor:
            for pid in project_ids:
                cursor.execute("""
                    INSERT INTO bugapp_projectuser (user_id, project_id)
                    VALUES (%s, %s)
                    ON CONFLICT DO NOTHING
                """, [selected_user, pid])

        messages.success(request, 'User assigned to project(s) successfully.')
        return redirect('project_list')

    return render(request, 'assign_user.html', {
        'users': users,
        'projects': projects,
        'selected_user': selected_user,
        'assigned_project_ids': assigned_project_ids
    })


@login_required
def bug_list(request):
    user_id = request.user.id
    company_id = get_user_company_id(user_id)
    selected_project = request.GET.get('project')

    with connection.cursor() as cursor:
        # Get projects of the user
        cursor.execute("""
            SELECT p.id, p.name FROM bugapp_projectuser pu
            JOIN bugapp_project p ON pu.project_id = p.id
            WHERE pu.user_id = %s
        """, [user_id])
        projects = cursor.fetchall()

        # Get bugs for selected project or all bugs if user has permission
        bugs = []
        if is_company_owner(user_id, company_id) or has_permission(user_id, company_id, 'can_view_all_bugs'):
            query = """
                SELECT b.id, b.title, b.severity, b.status,
                    u1.username AS reported_by,
                    u2.username AS assigned_to,
                    d.name AS assigned_department,
                    p.name AS project_name,
                    ds.name AS dev_status,
                    qs.name AS qa_status,
                    b.module,
                    b.submodule,
                    b.created_at,
                    b.updated_at
                FROM bugapp_bug b
                LEFT JOIN auth_user u1 ON b.reported_by_id = u1.id
                LEFT JOIN auth_user u2 ON b.assigned_to_id = u2.id
                LEFT JOIN bugapp_department d ON b.assigned_department_id = d.id
                LEFT JOIN bugapp_project p ON b.project_id = p.id
                LEFT JOIN bugapp_bugstatus ds ON b.dev_status_id = ds.id
                LEFT JOIN bugapp_bugstatus qs ON b.qa_status_id = qs.id
                WHERE b.project_id IN (
                    SELECT project_id FROM bugapp_projectuser WHERE user_id = %s
                )
            """
            params = [user_id]
            if selected_project:
                query += " AND b.project_id = %s"
                params.append(selected_project)
        else:
            query = """
                SELECT b.id, b.title, b.severity, b.status,
                    u1.username AS reported_by,
                    u2.username AS assigned_to,
                    d.name AS assigned_department,
                    p.name AS project_name,
                    ds.name AS dev_status,
                    qs.name AS qa_status,
                    b.module,
                    b.submodule,
                    b.created_at,
                    b.updated_at
                FROM bugapp_bug b
                LEFT JOIN auth_user u1 ON b.reported_by_id = u1.id
                LEFT JOIN auth_user u2 ON b.assigned_to_id = u2.id
                LEFT JOIN bugapp_department d ON b.assigned_department_id = d.id
                LEFT JOIN bugapp_project p ON b.project_id = p.id
                LEFT JOIN bugapp_bugstatus ds ON b.dev_status_id = ds.id
                LEFT JOIN bugapp_bugstatus qs ON b.qa_status_id = qs.id
                WHERE (b.project_id IN (
                    SELECT project_id FROM bugapp_projectuser WHERE user_id = %s
                ) OR b.assigned_to_id = %s OR b.reported_by_id = %s)
            """
            params = [user_id, user_id, user_id]
            if selected_project:
                query += " AND b.project_id = %s"
                params.append(selected_project)

        cursor.execute(query, params)
        bugs = cursor.fetchall()

    return render(request, 'bug_list.html', {
        'projects': projects,
        'bugs': bugs,
        'selected_project': selected_project
    })

# Helper function to check permissions
def has_permission(user_id, company_id, codename):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT 1
            FROM bugapp_userrole ur
            JOIN bugapp_rolehierarchy rh ON ur.role_hierarchy_id = rh.id
            JOIN bugapp_permission p ON rh.id = p.role_hierarchy_id
            WHERE ur.user_id = %s AND rh.company_id = %s AND p.codename = %s
        """, [user_id, company_id, codename])
        return cursor.fetchone() is not None

# Helper function to check if bug is assigned to user
def is_bug_assigned_to_user(user_id, bug_id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT 1 FROM bugapp_bug
            WHERE id = %s AND (assigned_to_id = %s OR reported_by_id = %s)
        """, [bug_id, user_id, user_id])
        return cursor.fetchone() is not None