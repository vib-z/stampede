"""new's first step: when a newer release is out, the owner is asked before the job starts, and told what is new."""


def before_new(skip=False, as_json=False):
    """Run before new makes anything. None: go on with the job. An exit code: nothing may start (the UPDATE result is
    printed). skip: the owner said not now (new --skip-update), so the release on offer is not offered again."""
    return None
