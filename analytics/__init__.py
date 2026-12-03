"""
Analytics and data-science layer, built only on real scraped data.

Every module reads the CSVs the collector commits to ``data/real`` and
nothing else. No module ever falls back to synthetic data: when there is not
yet enough real history for a method to be meaningful, the module reports
``status: "collecting"`` with how much data it has and how much it needs, and
the report says so in plain words.

Run everything with ``python -m analytics.run_all``.
"""
