# Preprint review and release checks

[Read the preprint](../paper/PlasticBypass.pdf) · [View the source](../paper/main.tex) · [Reproduce the results](../reproducibility/ARTIFACT_APPENDIX.md)

## Authorship

The paper credits **ryium**. [publication.json](../publication.json) sets the byline, title, year, version and repository. Optional affiliation, email and ORCID fields are omitted. After changing the configuration, run `python -I -B reproducibility/scripts/metadata.py --write` from the repository root. This updates the LaTeX identity, the README BibTeX entry and [CITATION.cff](../CITATION.cff). Rebuild the PDF and check the visible byline and PDF properties together.

## Rebuild the paper

With pdfLaTeX, Latin Modern, BibTeX and the packages listed in the preamble installed locally, run `make -B -C paper`. Alternatively, run these commands from the paper directory.

```sh
pdflatex -no-shell-escape -halt-on-error -jobname=PlasticBypass main.tex
bibtex PlasticBypass
pdflatex -no-shell-escape -halt-on-error -jobname=PlasticBypass main.tex
pdflatex -no-shell-escape -halt-on-error -jobname=PlasticBypass main.tex
```

Inspect each page, including mathematical notation, figures, tables and citations. Review warnings and searchable text. Check the PDF links in both READMEs. Keep the compiled manuscript under version control and leave TeX intermediates out.

## Verify the release candidate

Run the checks from the repository root with the four evidence archives in the separate staging directory.

```sh
python -I -B reproducibility/verify_paper_numbers.py ../release_staging
python -I -B -m unittest discover -s reproducibility/tests
python -I -B reproducibility/scripts/audit_public.py ../release_staging --require-identity
```

Check [archive digests](../reproducibility/RELEASE_SHA256SUMS.txt), [third-party acknowledgments](../NOTICE), and permission to distribute the evidence. The paper and figures use CC BY 4.0. The code uses Apache-2.0. Keep the evidence archives outside Git. Public distribution requires a separate decision.
