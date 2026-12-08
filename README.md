# PIVOT project website

[Live project page](https://anda-he.github.io/PIVOT-Web/).

A static research project page for PIVOT, separate from the [codebase](https://github.com/Anda-he/PIVOT-CodeBase). GitHub Pages serves `index.html` from the root of `main`.

The figures and videos are PIVOT paper/supplement assets. Charts on the page use the reported evaluation values; the examples are qualitative. The paper and project links can be updated once the preprint is public.

To preview locally: `python -m http.server 8000`, then open http://localhost:8000.

The interactive charts use measured trajectory samples, reference-match profiles, and reported table values. See [data notes](assets/DATA_NOTES.md). The site requires no build step.

The trace and reference-matching viewers replay recorded observations, and paired demonstrations can play side by side. Motion effects respect reduced-motion preferences.
