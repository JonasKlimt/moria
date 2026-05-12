@ECHO OFF
REM Command file for Sphinx documentation

if "%SPHINXBUILD%" == "" (
	set SPHINXBUILD=sphinx-build
)
set BUILDDIR=build
set ALLSPHINXOPTS=-c . -d %BUILDDIR%/doctrees %SPHINXOPTS%
set SOURCEDIR=source

if NOT "%PAPER%" == "" (
	set ALLSPHINXOPTS=-D latex_paper_size=%PAPER% %ALLSPHINXOPTS%
)

if "%1" == "" goto help

if "%1" == "help" (
	:help
	echo.Please use `make ^<target^>` where ^<target^> is one of
	echo.  html       to make standalone HTML files
	echo.  dirhtml    to make HTML files named index.html in directories
	echo.  singlehtml to make a single large HTML file
	echo.  pickle     to make pickle files
	echo.  json       to make JSON files
	echo.  htmlhelp   to make HTML files and an HTML help project
	echo.  qthelp     to make HTML files and a qthelp project
	echo.  devhelp    to make HTML files and a Devhelp project
	echo.  epub       to make an EPUB file
	echo.  latex      to make LaTeX files, you can set PAPER=a4 or PAPER=letter
	echo.  latexpdf   to make LaTeX files and run pdflatex
	echo.  latexpdfwindows to make LaTeX files and run pdftex twice
	echo.  text       to make text files
	echo.  man        to make manual pages
	echo.  texinfo    to make Texinfo files
	echo.  gettext    to make PO message catalogs
	echo.  changes    to make an overview of all changed/added/deprecated items
	echo.  xml        to make Docutils-native XML files
	echo.  pseudoxml  to make pseudoxml-XML files for display purposes
	echo.  linkcheck  to check all external links for integrity
	echo.  doctest    to run all doctests embedded in the documentation
	echo.  coverage   to run coverage check of the documentation
	goto end
)

if "%1" == "clean" (
	for /d %%i in (%BUILDDIR%\*) do (rmdir /q /s %%i)
	del /q /s %BUILDDIR%\*
	goto end
)

REM Run sphinx-build command.
%SPHINXBUILD% -M %1 %SOURCEDIR% %BUILDDIR% %ALLSPHINXOPTS% %O%

goto end

:end
popd
