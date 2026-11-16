"""Explicit uncalibrated weighted components; no gold-based fitting."""


def combined_score(symbolic,visual,weights):
    return weights['symbolic']*symbolic+weights['visual']*visual
