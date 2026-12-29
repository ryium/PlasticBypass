# The .tex file and the figure PDFs are sufficient for an offline build.
# Standard pdfLaTeX, BibTeX and GNU Make. No external command execution in TeX.
.PHONY: all clean
all: PlasticBypass.pdf

FIGURES = figures/mechanism.pdf figures/controls.pdf figures/sessions.pdf figures/decay.pdf figures/depth.pdf figures/geometry.pdf
FLAGS = -no-shell-escape -halt-on-error -file-line-error -interaction=nonstopmode -jobname=PlasticBypass
PlasticBypass.pdf: main.tex identity.tex references.bib $(FIGURES)
	pdflatex $(FLAGS) main.tex
	bibtex PlasticBypass
	pdflatex $(FLAGS) main.tex
	pdflatex $(FLAGS) main.tex

clean:
	$(RM) PlasticBypass.aux PlasticBypass.log PlasticBypass.bbl PlasticBypass.blg PlasticBypass.out
