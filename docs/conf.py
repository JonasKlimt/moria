# Configuration file for the Sphinx documentation builder.
#
# This file only contains a selection of the most common options. For a full
# list see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

# -- Path setup --------------------------------------------------------------

import os
import sys

# If extensions (or modules to document with autodoc) are in another directory,
# add these directories to sys.path here. If the directory is relative to the
# source code, use os.path.abspath to make it absolute, like shown here.
sys.path.insert(0, os.path.abspath('../../'))


# -- Project information -----------------------------------------------

project = 'parametrized_LCI_model_mineralsupplychain'
copyright = '2024, Jonas Klimt, CML, Leiden University'
author = 'Jonas Klimt, CML, Leiden University'
release = '0.1.0'


# -- General configuration ---------------------------------------------------

# Add any Sphinx extension module names here, as strings. They can be
# extensions coming with sphinx.contrib.* or your custom ones.
extensions = [
    'sphinx.ext.autodoc',
    'sphinx.ext.napoleon',
    'sphinx.ext.intersphinx',
    'sphinx.ext.mathjax',
    'sphinx_rtd_theme',
]

# Add any paths that contains templates here, relative to this directory.
templates_path = ['_templates']

# List of patterns, relative to source directory, that should be excluded when
# building the documentation. See the pattern matching documentation of the
# Sphinx docs for an explanation.
exclude_patterns = []

# -- Options for HTML output -------------------------------------------------

# The theme to use for HTML and PDF output.
html_theme = 'sphinx_rtd_theme'

# Add any paths that contain custom static files (such as style sheets) here,
# relative to this directory. They are not relative to the build directory.
# If using a relative path, be aware that it will be affected by working
# directory when running sphinx-build. If using an absolute path, the files
# will be copied as-is.
html_static_path = ['_static']

# Theme options are theme-specific and depend on the theme you are using.
html_theme_options = {
    'logo_only': False,
    'display_version': True,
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
