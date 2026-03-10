"""
dashboard/app.py
─────────────────
Dash application factory. Import create_app() in main.py.
"""

from __future__ import annotations
import dash
import dash_bootstrap_components as dbc

from dashboard.layout import create_layout
from dashboard.callbacks import register_callbacks


def create_app() -> dash.Dash:
    app = dash.Dash(
        __name__,
        external_stylesheets=[
            dbc.themes.DARKLY,
            "https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@300;400;500;600&family=Space+Grotesk:wght@300;400;500;600;700&display=swap",
        ],
        suppress_callback_exceptions=True,
        title="PharmaQuant",
        update_title=None,
        meta_tags=[{"name": "viewport",
                    "content": "width=device-width, initial-scale=1"}],
    )
    app.layout = create_layout()
    register_callbacks(app)
    return app
