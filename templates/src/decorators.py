def singleton(cls):
    """Class decorator — returns the same instance on every call."""
    _instances: dict = {}

    def get_instance(*args, **kwargs):
        if cls not in _instances:
            _instances[cls] = cls(*args, **kwargs)
        return _instances[cls]

    return get_instance
