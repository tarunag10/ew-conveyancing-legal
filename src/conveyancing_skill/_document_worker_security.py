"""Narrow containment for image-processing workers; not a dependency audit fix."""
import sys
from importlib.abc import MetaPathFinder

# Neither supported extraction path needs Pillow's image arithmetic.
_BLOCKED = frozenset(("PIL.ImageMath", "PIL._imagingmath"))


class _NoImageMath(MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname in _BLOCKED:
            raise ImportError("ImageMath is not permitted in document extraction workers")
        return None


def deny_image_math():
    """Call in a fresh worker, before any optional document provider loads."""
    if _BLOCKED.intersection(sys.modules):
        raise RuntimeError("ImageMath already loaded in document extraction worker")
    sys.meta_path.insert(0, _NoImageMath())


def limit_worker_memory(cap):
    """Linux address-space ceiling; other platforms rely on timeout and input limits."""
    if sys.platform.startswith("linux"):
        import resource
        _, hard = resource.getrlimit(resource.RLIMIT_AS)
        cap = cap if hard == resource.RLIM_INFINITY else min(hard, cap)
        resource.setrlimit(resource.RLIMIT_AS, (cap, hard))
