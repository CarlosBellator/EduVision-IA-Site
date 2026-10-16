import os
from django.conf import settings


def seo_context(request):
    """
    Context processor para injetar variáveis de SEO e publicação em todos os templates.
    """
    host = request.get_host()
    # Identifica se a requisição está em HTTPS (inclusive via proxy Vercel)
    is_secure = request.is_secure() or request.headers.get('x-forwarded-proto') == 'https'
    scheme = 'https' if is_secure else request.scheme
    canonical_base = f"{scheme}://{host}"

    return {
        'SITE_NAME': 'EduVision IA',
        'SITE_URL': canonical_base,
        'CANONICAL_URL': f"{canonical_base}{request.path}",
        'GOOGLE_SITE_VERIFICATION': getattr(settings, 'GOOGLE_SITE_VERIFICATION', os.environ.get('GOOGLE_SITE_VERIFICATION', '')),
    }
