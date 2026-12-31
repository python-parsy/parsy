The future of parsy
===================

Parsy is a highly stable library, with no plans for significant backwards
incompatible changes.

This decision limits the ways that parsy can evolve, so this page exists to
document issues that could be addressed in a fork or in a future,
backwards-incompatible version of parsy.

It may also be that the answer to the problems below is simply to use a very
different parsing approach, and keep parsy focused on the niche it works for.
See :ref:`other-python-parsing-libraries`.

- Improve static type checking, tracking the return type of the parser output.
  See `typed parsy <https://github.com/python-parsy/typed-parsy>`_. There are
  particular challenges around finding good replacements for ``seq()``,
  especially the keyword argument version which is widely used for creating
  readable parsing code.

- Handle deeply nested expressions without hitting recursion limits, see `issue
  86 <https://github.com/python-parsy/parsy/issues/86>`_

- Better solution to backtracking, see `issue 78
  <https://github.com/python-parsy/parsy/issues/78>`_.

- Better error messages:

  - `issue 77 <https://github.com/python-parsy/parsy/issues/77>`_ describes how
    it is hard to get both nice descriptive error messages while keeping
    accurate information about the point at which parsing failed.
