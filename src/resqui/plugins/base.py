class PluginInitError(Exception):
    """Thrown if the initialisation of a plugin fails (e.g. missing GITHUB token)"""

    pass

class PluginRateLimitError(Exception):
    """Thrown if a plugin fails to assess its indicators due to rate limit issues"""
    
    pass

class IndicatorPlugin:
    """Skeleton for an Indicator Plugin"""

    name = None
    version = None
    id = None
    indicators = []
    supports_local_path = False
    requires = []
