# App icons

The icons in the repository root are what phones use. Two sets are kept here:

- `regular/` – the normal neon C with keyhole
- `christmas/` – the same with neon string lights and snowflakes (winter 2026, variant B of `christmas/make.py`)

To switch sets, copy the five PNG files of one folder into the root and change the `?v=` value
after the icon names in `index.html` and `manifest.webmanifest`, so phones fetch the new files.
On iPhone the home-screen icon only changes when the app is removed and added to the home screen again.
