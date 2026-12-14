# This is an auto-generated Django model module.
# You'll have to do the following manually to clean this up:
#   * Rearrange models' order
#   * Make sure each model has one field with primary_key=True
#   * Make sure each ForeignKey and OneToOneField has `on_delete` set to the desired behavior
#   * Remove `managed = False` lines if you wish to allow Django to create, modify, and delete the table
# Feel free to rename the models, but don't rename db_table values or field names.
from django.db import models


class AccountAccessHistory(models.Model):
    access_change_id = models.AutoField(primary_key=True)
    user = models.ForeignKey('Users', models.DO_NOTHING)
    admin = models.ForeignKey('Users', models.DO_NOTHING, related_name='accountaccesshistory_admin_set')
    is_active = models.IntegerField()
    reason = models.CharField(max_length=1000)
    changed_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'account_access_history'


class AlterationRequests(models.Model):
    alteration_id = models.AutoField(primary_key=True)
    order = models.ForeignKey('Orders', models.DO_NOTHING)
    issue = models.TextField()
    status = models.CharField(max_length=11)

    class Meta:
        managed = False
        db_table = 'alteration_requests'


class FabricRecords(models.Model):
    fabric_id = models.AutoField(primary_key=True)
    order = models.OneToOneField('Orders', models.DO_NOTHING)
    source = models.CharField(max_length=8)
    quantity = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    received_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'fabric_records'


class FitFeedback(models.Model):
    feedback_id = models.AutoField(primary_key=True)
    order = models.OneToOneField('Orders', models.DO_NOTHING)
    rating = models.IntegerField()
    notes = models.TextField(blank=True, null=True)
    tailor_dismissed_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'fit_feedback'


class MeasurementPermissions(models.Model):
    permission_id = models.AutoField(primary_key=True)
    profile = models.ForeignKey('MeasurementProfiles', models.DO_NOTHING)
    tailor = models.ForeignKey('TailorProfiles', models.DO_NOTHING)
    granted_at = models.DateTimeField()
    revoked_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'measurement_permissions'


class MeasurementProfiles(models.Model):
    profile_id = models.AutoField(primary_key=True)
    customer = models.ForeignKey('Users', models.DO_NOTHING)
    profile_name = models.CharField(max_length=80)
    gender = models.CharField(max_length=6)

    class Meta:
        managed = False
        db_table = 'measurement_profiles'


class MeasurementValues(models.Model):
    value_id = models.AutoField(primary_key=True)
    version = models.ForeignKey('MeasurementVersions', models.DO_NOTHING)
    measurement_name = models.CharField(max_length=50)
    value_cm = models.DecimalField(max_digits=5, decimal_places=2)

    class Meta:
        managed = False
        db_table = 'measurement_values'
        unique_together = (('version', 'measurement_name'),)


class MeasurementVersions(models.Model):
    version_id = models.AutoField(primary_key=True)
    profile = models.ForeignKey(MeasurementProfiles, models.DO_NOTHING)
    version_no = models.IntegerField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'measurement_versions'
        unique_together = (('profile', 'version_no'),)


class NotificationReads(models.Model):
    pk = models.CompositePrimaryKey('user_id', 'event_type', 'event_id')
    user = models.ForeignKey('Users', models.DO_NOTHING)
    event_type = models.CharField(max_length=32)
    event_id = models.IntegerField()
    read_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'notification_reads'


class OrderRequests(models.Model):
    request_id = models.AutoField(primary_key=True)
    customer = models.ForeignKey('Users', models.DO_NOTHING)
    tailor = models.ForeignKey('TailorProfiles', models.DO_NOTHING)
    service = models.ForeignKey('TailorServices', models.DO_NOTHING)
    profile = models.ForeignKey(MeasurementProfiles, models.DO_NOTHING)
    style = models.ForeignKey('StyleProfiles', models.DO_NOTHING, blank=True, null=True)
    fabric_source = models.CharField(max_length=8)
    customer_notes = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=9)
    created_at = models.DateTimeField()
    stitching_details = models.TextField(blank=True, null=True)
    fabric_type = models.CharField(max_length=80, blank=True, null=True)
    fabric_color = models.CharField(max_length=80, blank=True, null=True)
    fabric_preferences = models.TextField(blank=True, null=True)
    reference_image_path = models.CharField(max_length=200, blank=True, null=True)
    pickup_address = models.CharField(max_length=500, blank=True, null=True)
    pickup_phone = models.CharField(max_length=20, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'order_requests'


class OrderStatusHistory(models.Model):
    history_id = models.AutoField(primary_key=True)
    order = models.ForeignKey('Orders', models.DO_NOTHING)
    status = models.CharField(max_length=30)
    changed_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'order_status_history'


class Orders(models.Model):
    order_id = models.AutoField(primary_key=True)
    quotation = models.OneToOneField('Quotations', models.DO_NOTHING)
    measurement_version = models.ForeignKey(MeasurementVersions, models.DO_NOTHING)
    style_snapshot = models.JSONField()
    status = models.CharField(max_length=9)
    confirmed_at = models.DateTimeField()
    pickup_dispatched_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'orders'


class Quotations(models.Model):
    quotation_id = models.AutoField(primary_key=True)
    request = models.ForeignKey(OrderRequests, models.DO_NOTHING)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    deadline = models.DateField()
    status = models.CharField(max_length=18)
    revision_note = models.CharField(max_length=1000, blank=True, null=True)
    outfit_prices = models.JSONField(blank=True, null=True)
    pickup_fee = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    tailor_decline_dismissed_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'quotations'


class RequestOutfits(models.Model):
    outfit_id = models.AutoField(primary_key=True)
    request = models.ForeignKey(OrderRequests, models.DO_NOTHING)
    position = models.PositiveSmallIntegerField()
    measurement_version = models.ForeignKey(MeasurementVersions, models.DO_NOTHING)
    style = models.ForeignKey('StyleProfiles', models.DB_SET_NULL, blank=True, null=True)
    stitching_details = models.TextField()

    class Meta:
        managed = False
        db_table = 'request_outfits'
        unique_together = (('request', 'position'),)


class StyleProfiles(models.Model):
    style_id = models.AutoField(primary_key=True)
    customer = models.ForeignKey('Users', models.DO_NOTHING)
    name = models.CharField(max_length=80)
    preferences = models.JSONField()

    class Meta:
        managed = False
        db_table = 'style_profiles'


class TailorProfiles(models.Model):
    tailor_id = models.AutoField(primary_key=True)
    user = models.OneToOneField('Users', models.DO_NOTHING)
    shop_name = models.CharField(max_length=120)
    city = models.CharField(max_length=60)
    address = models.CharField(max_length=255)
    max_active_orders = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'tailor_profiles'


class TailorServices(models.Model):
    service_id = models.AutoField(primary_key=True)
    tailor = models.ForeignKey(TailorProfiles, models.DO_NOTHING)
    garment_type = models.CharField(max_length=60)
    base_price = models.DecimalField(max_digits=10, decimal_places=2)
    avg_days = models.IntegerField()
    specialization = models.CharField(max_length=5, blank=True, null=True)
    is_enabled = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'tailor_services'
        unique_together = (('tailor', 'specialization'),)


class Users(models.Model):
    user_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100)
    email = models.CharField(unique=True, max_length=150)
    phone = models.CharField(max_length=20, blank=True, null=True)
    password_hash = models.CharField(max_length=255)
    role = models.CharField(max_length=8)
    is_active = models.IntegerField()
    must_change_password = models.IntegerField()
    created_at = models.DateTimeField()
    last_signed_in_at = models.DateTimeField(blank=True, null=True)
    sign_in_tracking_started = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'users'
