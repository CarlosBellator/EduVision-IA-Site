import os
from django.conf import settings


def seo_context(request):
    """
    Context processor para injetar variáveis de SEO e publicação em todos os templates.
    """
    canonical_base = settings.SITE_URL

    return {
        'SITE_NAME': 'EduVision IA',
        'SITE_URL': canonical_base,
        'CANONICAL_URL': f"{canonical_base}{request.path}",
        'GOOGLE_SITE_VERIFICATION': getattr(settings, 'GOOGLE_SITE_VERIFICATION', os.environ.get('GOOGLE_SITE_VERIFICATION', '')),
    }
