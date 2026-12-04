"""Test models for djslots."""

from __future__ import annotations

from django.db import models


class Widget(models.Model):
    name = models.CharField(max_length=50)

    class Meta:
        app_label = "testapp"


class Gadget(models.Model):
    title = models.CharField(max_length=50)

    class Meta:
        app_label = "testapp"
