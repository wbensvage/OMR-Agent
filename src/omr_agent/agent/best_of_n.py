"""Stable best-of-N selection; never reads evaluation errors."""


def select(candidates, score_key='score'):
    if not candidates:
        raise ValueError('Empty candidate pool')
    return min(enumerate(candidates),key=lambda pair:(pair[1][score_key],pair[0]))[0]
