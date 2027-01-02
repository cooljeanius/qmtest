##############################################################################
#
# Copyright (c) 2002 Zope Corporation and Contributors. All Rights Reserved.
#
# This software is subject to the provisions of the Zope Public License,
# Version 2.1 (ZPL).  A copy of the ZPL should accompany this distribution.
# THIS SOFTWARE IS PROVIDED "AS IS" AND ANY AND ALL EXPRESS OR IMPLIED
# WARRANTIES ARE DISCLAIMED, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
# WARRANTIES OF TITLE, MERCHANTABILITY, AGAINST INFRINGEMENT, AND FITNESS
# FOR A PARTICULAR PURPOSE
#
##############################################################################
"""Very Safe Python Expressions
"""
import sys
__rcs_id__ = '$Id$'
__version__ = '$Revision$'[11:-2]


try:
    import string
    from string import strip, translate
    nltosp = string.maketrans('\r\n', '  ')
except ImportError:
    def translate(text, table): return text.translate(table)
    strip = str.strip
    nltosp = str.maketrans('\r\n', '  ')
gparse = None


def default_slicer(env, s, *ind):
    l = len(ind)
    if l == 2:
        return s[ind[0]:ind[1]]
    elif l == 1:
        return s[ind[0]:]
    return s[:]


def careful_mul(env, *factors):
    # r = result (product of all factors)
    # c = count (product of all non-sequence factors)
    # s flags whether any of the factors is a sequence
    r = c = 1
    s = None
    for factor in factors:
        try:
            l = len(factor)
            s = 1
        except TypeError:
            c = c*factor
        if s and c > 1000:
            raise TypeError(
                'Illegal sequence repeat (too many repetitions: %d)' % c)
        r = r*factor
    return r


default_globals = {
    '__builtins__': {},
    '__guarded_mul__':       careful_mul,
    '__guarded_getattr__': lambda env, inst, name: getattr(inst, name),
    '__guarded_getitem__': lambda env, coll, key:  coll[key],
    '__guarded_getslice__':  default_slicer,
}


class Eval:
    """Provide a very-safe environment for evaluating expressions

    This class lets you overide operations, __power__, __mul__,
    __div__, __mod__, __add__, __sub__, __getitem__, __lshift__,
    __rshift__, __and__, __xor__, __or__,__pos__, __neg__, __not__,
    __repr__, __invert__, and __getattr__.

    For example, __mult__ might be overridden to prevent expressions like::

      'I like spam' * 100000000

    or to disallow or limit attribute access.

    """

    def __init__(self, expr, globals=default_globals):
        """Create a 'safe' expression

        where:

          expr -- a string containing the expression to be evaluated.

          globals -- A global namespace.
        """
        global gparse
        if gparse is None:
            from . import gparse

        expr = strip(expr)

        self.__name__ = expr
        expr = translate(expr, nltosp)
        self.expr = expr
        self.globals = globals

        co = compile(expr, '<string>', 'eval')

        names = list(co.co_names)

        # Check for valid names, disallowing names that begin with '_' or
        # 'manage'. This is a DC specific rule and probably needs to be
        # made customizable!
        for name in names:
            if name[:1] == '_' and name not in ('_', '_vars', '_getattr'):
                raise TypeError('illegal name used in expression')

        used = {}
        if sys.version_info[0] >= 3:
            import ast
            for node in ast.walk(ast.parse(expr, mode='eval')):
                if isinstance(node, ast.Name) and isinstance(node.ctx,
                                                             ast.Load):
                    used[node.id] = 1
        else:
            i = 0
            code = co.co_code
            l = len(code)
            LOAD_NAME = 101
            HAVE_ARGUMENT = 90
            while i < l:
                c = ord(code[i])
                if c == LOAD_NAME:
                    name = names[ord(code[i+1])+256*ord(code[i+2])]
                    used[name] = 1
                    i = i+3
                elif c >= HAVE_ARGUMENT:
                    i = i+3
                else:
                    i = i+1

        self.code = gparse.compile(expr, '<string>', 'eval')
        self.used = tuple(used.keys())

    def eval(self, mapping):
        d = {'_vars': mapping}
        code = self.code
        globals = self.globals
        for name in self.used:
            try:
                d[name] = mapping.getitem(name, 0)
            except KeyError:
                if name == '_getattr':
                    d['__builtins__'] = globals
                    exec(compiled_getattr, d)

        return eval(code, globals, d)

    def __call__(self, **kw):
        return eval(self.code, self.globals, kw)


compiled_getattr = compile(
    'def _getattr(o,n): return __guarded_getattr__(_vars,o,n)',
    '<string>', 'exec')
