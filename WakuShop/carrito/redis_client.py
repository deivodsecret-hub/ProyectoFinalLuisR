import redis
from django.conf import settings
if settings.MODO_LOCAL:
    import fakeredis
    r = fakeredis.FakeRedis(decode_responses=True)
else:
    r = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True,
                             socket_connect_timeout=2, socket_timeout=2)
