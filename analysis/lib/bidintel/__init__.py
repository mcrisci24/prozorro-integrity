# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Shared bid-intelligence engine: one implementation for training, the dashboard and the API.

    features   point-in-time feature definitions (fitted constants live in each model bundle)
    model      JSON model bundles and a numpy scorer (logistic, LightGBM trees, structural)
    engine     price curve, historical support, expected-profit optimizer, stability, product state

Outputs are estimated probabilities of winning a lot at a given price, from public Prozorro history. They are not
causal effects of a price change, and simulated expected profits are not realized profits.
"""
from . import engine, features, model  # noqa: F401
