from django.db import models
from django.contrib.auth.models import User

class RoleHierarchy(models.Model):
    name = models.CharField(max_length=100)
    parent = models.ForeignKey('self', null=True, blank=True, on_delete=models.CASCADE, related_name='children')
    level = models.PositiveIntegerField(default=0)
    company = models.ForeignKey('Company', on_delete=models.CASCADE)  # Link to company

    def __str__(self):
        return self.name

class Permission(models.Model):
    role_hierarchy = models.ForeignKey(RoleHierarchy, on_delete=models.CASCADE, related_name='permissions')
    name = models.CharField(max_length=100)
    codename = models.CharField(max_length=100)

    class Meta:
        unique_together = ('role_hierarchy', 'codename')  # ✅ Composite uniqueness

    def __str__(self):
        return f"{self.name} ({self.role_hierarchy.name})"

class Company(models.Model):
    name = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

class Department(models.Model):
    name = models.CharField(max_length=100)
    company = models.ForeignKey(Company, on_delete=models.CASCADE)

    def __str__(self):
        return self.name

class Position(models.Model):
    name = models.CharField(max_length=100)
    department = models.ForeignKey(Department, on_delete=models.CASCADE)

    def __str__(self):
        return self.name

class UserRole(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    role_hierarchy = models.ForeignKey(RoleHierarchy, on_delete=models.CASCADE)

    def __str__(self):
        return f"{self.user.username} - {self.role_hierarchy.name}"

class Project(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

class ProjectUser(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    project = models.ForeignKey(Project, on_delete=models.CASCADE)

class BugStatus(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    category = models.CharField(max_length=20, choices=[
        ('dev', 'Developer Status'),
        ('qa', 'QA Status'),
        ('general', 'General Status'),
    ])

    def __str__(self):
        return f"{self.name} ({self.company.name} - {self.category})"

class BugComment(models.Model):
    bug = models.ForeignKey('Bug', on_delete=models.CASCADE, related_name='comments')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

class BugAttachment(models.Model):
    bug = models.ForeignKey('Bug', on_delete=models.CASCADE, related_name='attachments')
    file = models.FileField(upload_to='bug_attachments/')
    uploaded_by = models.ForeignKey(User, on_delete=models.CASCADE)
    uploaded_at = models.DateTimeField(auto_now_add=True)

class Bug(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField()
    reported_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reported_bugs')
    dev_status = models.ForeignKey(BugStatus, on_delete=models.SET_NULL, null=True, blank=True, related_name='dev_bugs')
    qa_status = models.ForeignKey(BugStatus, on_delete=models.SET_NULL, null=True, blank=True, related_name='qa_bugs')
    module = models.CharField(max_length=100, null=True, blank=True)
    submodule = models.CharField(max_length=100, null=True, blank=True)
    assigned_to = models.ForeignKey(User, on_delete=models.CASCADE, related_name='assigned_bugs', null=True, blank=True)
    assigned_department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(max_length=50, default='Open')
    severity = models.CharField(max_length=20, choices=[
        ('Low', 'Low'), ('Medium', 'Medium'), ('High', 'High'), ('Critical', 'Critical')
    ])
    created_at = models.DateTimeField(auto_now_add=True)
    project = models.ForeignKey(Project, on_delete=models.SET_NULL, null=True)
    updated_at = models.DateTimeField(auto_now=True)
    comment = models.TextField(blank=True, null=True)
    general_status = models.ForeignKey(
    BugStatus, on_delete=models.SET_NULL,
    null=True, blank=True, related_name='general_bugs'
    )

class BugHistory(models.Model):
    bug = models.ForeignKey('Bug', on_delete=models.CASCADE, related_name='history')
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    field_name = models.CharField(max_length=50)
    old_value = models.TextField(blank=True, null=True)
    new_value = models.TextField(blank=True, null=True)
    changed_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.bug.title} - {self.field_name} changed by {self.user.username} at {self.changed_at}"