# Configuration file for the Sphinx documentation builder.
#
# This file only contains a selection of the most common options. For a full
# list see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

# -- Path setup --------------------------------------------------------------

import os
import re
import sys

# If extensions (or modules to document with autodoc) are in another directory,
# add these directories to sys.path here. If the directory is relative to the
# source code, use os.path.abspath to make it absolute, like shown here.
sys.path.insert(0, os.path.abspath('../../'))


# -- Project information -----------------------------------------------

project = 'moria'
copyright = '2026, Jonas Klimt, CML, Leiden University'
author = 'Jonas Klimt, CML, Leiden University'
# Single source of the version: moria/__init__.py
with open(os.path.join(os.path.dirname(__file__), '../../moria/__init__.py'), encoding='utf-8') as f:
    release = re.search(r'^__version__ = "(.+)"', f.read(), re.MULTILINE).group(1)


# -- General configuration ---------------------------------------------------

# Add any Sphinx extension module names here, as strings. They can be
# extensions coming with sphinx.contrib.* or your custom ones.
extensions = [
    'sphinx.ext.autodoc',
    'sphinx.ext.napoleon',
    'sphinx.ext.intersphinx',
    'sphinx.ext.mathjax',
    'sphinx.ext.extlinks',
    'sphinx_rtd_theme',
]

# :repo:`title <path/in/repo>` links to a file on the main branch on GitHub
extlinks = {'repo': ('https://github.com/JonasKlimt/moria/blob/main/%s', '%s')}

# List of patterns, relative to source directory, that should be excluded when
# building the documentation. See the pattern matching documentation of the
# Sphinx docs for an explanation.
exclude_patterns = []

# -- Options for HTML output -------------------------------------------------

# The theme to use for HTML and PDF output.
html_theme = 'sphinx_rtd_theme'
html_static_path = ['_static']
html_logo = '_static/moria_logo.svg'
html_favicon = '_static/moria_logo.svg'

# Theme options are theme-specific and depend on the theme you are using.
html_theme_options = {
    'logo_only': False,
    'prev_next_buttons_location': 'bottom',
    'style_external_links': False,
}

# -- Options for autodoc extension -------------------------------------------

autodoc_default_options = {
    'members': True,
    'undoc-members': True,
    'show-inheritance': True,
    'member-order': 'bysource',
}

# Napoleon settings
napoleon_google_docstring = True
napoleon_numpy_docstring = True
napoleon_include_init_with_doc = False
napoleon_include_private_with_doc = False
napoleon_include_special_with_doc = True
napoleon_use_admonition_for_examples = False
napoleon_use_admonition_for_notes = False
napoleon_use_admonition_for_references = False
napoleon_use_param = True
napoleon_use_rtype = True
napoleon_preprocess_types = False
napoleon_type_aliases = None
napoleon_attr_annotations = True
