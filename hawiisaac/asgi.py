"""
ASGI config for hawiisaac project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.0/howto/deployment/asgi/
"""

import utils.net
import utils.clients
import utils.http_session
import os

from django.core.asgi import get_asgi_application

import utils.transport
import utils.session
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'hawiisaac.settings')

application = get_asgi_application()
