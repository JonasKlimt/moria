.PHONY: help clean html dirhtml singlehtml pickle json htmlhelp qthelp devhelp epub latex latexpdf text man changes linkcheck doctest coverage gettext

help:
	@echo "Please use \`make <target>' where <target> is one of"
	@echo "  html       to make standalone HTML files"
	@echo "  dirhtml    to make HTML files named index.html in directories"
	@echo "  singlehtml to make a single large HTML file"
	@echo "  pickle     to make pickle files"
	@echo "  json       to make JSON files"
	@echo "  htmlhelp   to make HTML files and an HTML help project"
	@echo "  qthelp     to make HTML files and a qthelp project"
	@echo "  devhelp    to make HTML files and a Devhelp project"
	@echo "  epub       to make an EPUB file"
	@echo "  latex      to make LaTeX files, you can set PAPER=a4 or PAPER=letter"
	@echo "  latexpdf   to make LaTeX files and run them through pdflatex"
	@echo "  text       to make text files"
	@echo "  man        to make manual pages"
	@echo "  texinfo    to make Texinfo files"
	@echo "  gettext    to make PO message catalogs"
	@echo "  changes    to make an overview of all changed/added/deprecated items"
	@echo "  linkcheck  to check all external links for integrity"
	@echo "  doctest    to run all doctests embedded in the documentation (if enabled)"
	@echo "  coverage   to run coverage check of the documentation (if enabled)"

clean:
	rm -rf build/*

html:
	sphinx-build -b html -d build/doctrees source build/html
	@echo
	@echo "Build finished. The HTML pages are in build/html."

dirhtml:
	sphinx-build -b dirhtml -d build/doctrees source build/dirhtml
	@echo
	@echo "Build finished. The HTML pages are in build/dirhtml."

singlehtml:
	sphinx-build -b singlehtml -d build/doctrees source build/singlehtml
	@echo
	@echo "Build finished. The HTML pages are in build/singlehtml."

pickle:
	sphinx-build -b pickle -d build/doctrees source build/pickle
	@echo
	@echo "Build finished. The pickle files are in build/pickle."

json:
	sphinx-build -b json -d build/doctrees source build/json
	@echo
	@echo "Build finished. The JSON files are in build/json."

htmlhelp:
	sphinx-build -b htmlhelp -d build/doctrees source build/htmlhelp
	@echo
	@echo "Build finished. The HTML help files are in build/htmlhelp."

qthelp:
	sphinx-build -b qthelp -d build/doctrees source build/qthelp
	@echo
	@echo "Build finished. The qthelp files are in build/qthelp."

devhelp:
	sphinx-build -b devhelp -d build/doctrees source build/devhelp
	@echo
	@echo "Build finished. The devhelp files are in build/devhelp."

epub:
	sphinx-build -b epub -d build/doctrees source build/epub
	@echo
	@echo "Build finished. The ePub file is in build/epub."

latex:
	sphinx-build -b latex -d build/doctrees source build/latex
	@echo
	@echo "Build finished. The LaTeX files are in build/latex."

latexpdf:
	sphinx-build -b latex -d build/doctrees source build/latex
	cd build/latex && make all-pdf
	@echo
	@echo "Build finished. The PDF files are in build/latex."

text:
	sphinx-build -b text -d build/doctrees source build/text
	@echo
	@echo "Build finished. The text files are in build/text."

man:
	sphinx-build -b man -d build/doctrees source build/man
	@echo
	@echo "Build finished. The man pages are in build/man."

texinfo:
	sphinx-build -b texinfo -d build/doctrees source build/texinfo
	@echo
	@echo "Build finished. The texinfo files are in build/texinfo."

gettext:
	sphinx-build -b gettext -d build/doctrees source build/gettext
	@echo
	@echo "The message catalogs are in build/gettext."

changes:
	sphinx-build -b changes -d build/doctrees source build/changes
	@echo
	@echo "The overview file is in build/changes."

linkcheck:
	sphinx-build -b linkcheck -d build/doctrees source build/linkcheck
	@echo
	@echo "Link check complete; look for output in build/linkcheck/index.html."

doctest:
	sphinx-build -b doctest -d build/doctrees source build/doctest
	@echo
	@echo "Doctest complete; look for output in build/doctest/index.html."

coverage:
	sphinx-build -b coverage -d build/doctrees source build/coverage
	@echo
	@echo "Coverage complete; look for output in build/coverage/index.html."
