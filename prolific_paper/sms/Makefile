# Build with GNU Make and XeLaTeX on PATH. A references.bib also needs
# Biber and the biblatex-apa package from your TeX distribution.
XELATEX ?= xelatex
BIBER ?= biber
MAIN := Frozone_SMS
TEXFLAGS := -interaction=nonstopmode -halt-on-error -file-line-error
BIB := $(wildcard references.bib)

.PHONY: all force
.DELETE_ON_ERROR:

all: $(MAIN).pdf

force:
	$(MAKE) -B $(MAIN).pdf

$(MAIN).pdf: $(filter-out title-page.tex,$(wildcard *.tex)) $(BIB) Makefile
	$(XELATEX) $(TEXFLAGS) -no-pdf $(MAIN).tex
ifneq ($(BIB),)
	$(BIBER) $(MAIN)
endif
	$(XELATEX) $(TEXFLAGS) -no-pdf $(MAIN).tex
	$(XELATEX) $(TEXFLAGS) $(MAIN).tex
