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
"$Id$"
try:
    import token
    from token import (
        COLON,
        COMMA,
        DOT,
        ISTERMINAL,
        LPAR,
        LSQB,
        NAME,
        NUMBER,
        RPAR,
        STAR,
        STRING,
    )

    import parser
    import symbol
    from parser import ast2list, compileast, sequence2ast
    from symbol import (
        and_expr,
        and_test,
        arglist,
        argument,
        arith_expr,
        atom,
        comparison,
        expr,
        factor,
        not_test,
        power,
        shift_expr,
        subscript,
        subscriptlist,
        suite,
        term,
        test,
        trailer,
        xor_expr,
    )
    _modern_python = False
except ImportError:
    import ast as _ast
    _modern_python = True
    (test, suite, argument, arith_expr, shift_expr, subscriptlist,
     subscript, comparison, trailer, xor_expr, term, not_test, factor,
     atom, expr, arglist, power, and_test, and_expr, STAR, NAME, RPAR,
     LPAR, NUMBER, DOT, STRING, COMMA, ISTERMINAL, LSQB, COLON) = (0,) * 30
    try:
        import builtins as _builtins
    except ImportError:
        import __builtin__ as _builtins


class ParseError(Exception):
    pass


def munge(ast, STAR=STAR, DOT=DOT, LSQB=LSQB, COLON=COLON, trailer=trailer):
    ast0 = ast[0]
    if ISTERMINAL(ast0):
        return
    else:
        if ast0 == term and len(ast) > 2:
            keep_going = 1
            while keep_going:
                keep_going = 0
                start = 2
                for i in range(start, len(ast)-1):
                    if ast[i][0] == STAR:
                        ast[i-1:i+2] = [multi_munge(ast[i-1:i+2])]
                        keep_going = 1
                        break

            for a in ast[1:]:
                munge(a)

        elif ast0 == power:
            keep_going = 1
            while keep_going:
                keep_going = 0
                start = 2
                for i in range(start, len(ast)):
                    a = ast[i]
                    if a[0] == trailer:
                        if a[1][0] == DOT:
                            ast[:i+1] = dot_munge(ast, i)
                            keep_going = 1
                            start = 3
                            break
                        if a[1][0] == LSQB:
                            if (a[2][0] != subscriptlist or
                                    a[2][1][0] != subscript):
                                raise ParseError(
                                    'Unexpected form after left square brace')

                            slist = a[2]
                            if len(slist) == 2:
                                # One subscript, check for range and ...
                                sub = slist[1]
                                if sub[1][0] == DOT:
                                    raise ParseError(
                                        'ellipses are not supported')
                                l = len(sub)
                                if l < 3 and sub[1][0] != COLON:
                                    ast[:i+1] = item_munge(ast, i)
                                elif l < 5:
                                    ast[:i+1] = slice_munge(ast, i)
                                else:
                                    raise ParseError('Invalid slice')

                            else:
                                ast[:i+1] = item_munge(ast, i)
                            keep_going = 1
                            start = 3
                            break

            for a in ast[1:]:
                munge(a)
        else:
            for a in ast[1:]:
                munge(a)
    return ast


def slice_munge(ast, i):
    # Munge a slice access into a function call
    # Note that we must account for a[:], a[b:], a[:b], and a[b:c]
    name = ast[i][2][1]
    args = [arglist]
    append = args.append

    a = (factor, (power, (atom, (NAME, '_vars'))))
    a = (argument, (test, (and_test, (not_test, (comparison,
                                                 (expr, (xor_expr, (and_expr, (shift_expr, (arith_expr,
                                                                                            (term, a)))))))))))
    append(a)
    append([COMMA, ','])

    a = ast[:i]
    a = (argument, (test, (and_test, (not_test, (comparison,
                                                 (expr, (xor_expr, (and_expr, (shift_expr, (arith_expr,
                                                                                            (term, (factor, a))))))))))))
    append(a)

    sub = ast[i][2][1]
    l = len(sub)
    if sub[1][0] == COLON:
        if l == 3:
            append([COMMA, ','])
            a = (argument, (test, (and_test, (not_test, (comparison,
                                                         (expr, (xor_expr, (and_expr, (shift_expr, (arith_expr,
                                                                                                    (term, (factor, (power, (atom, (NUMBER, '0')))))))))))))))
            append(a)
            append([COMMA, ','])
            append([argument, sub[2]])
    else:
        append([COMMA, ','])
        append([argument, sub[1]])
        if l == 4:
            append([COMMA, ','])
            append([argument, sub[3]])

    return [power, [atom, [NAME, '__guarded_getslice__']],
            [trailer, [LPAR, '('], args, [RPAR, ')'],
             ]
            ]


def item_munge(ast, i):
    # Munge an item access into a function call
    name = ast[i][2][1]
    args = [arglist]
    append = args.append

    a = (factor, (power, (atom, (NAME, '_vars'))))
    a = (argument, (test, (and_test, (not_test, (comparison,
                                                 (expr, (xor_expr, (and_expr, (shift_expr, (arith_expr,
                                                                                            (term, a)))))))))))
    append(a)
    append([COMMA, ','])

    a = ast[:i]
    a = (argument, (test, (and_test, (not_test, (comparison,
                                                 (expr, (xor_expr, (and_expr, (shift_expr, (arith_expr,
                                                                                            (term, (factor, a))))))))))))
    append(a)
    append([COMMA, ','])

    for sub in ast[i][2][1:]:
        if sub[0] == COMMA:
            append(sub)
        else:
            if len(sub) != 2:
                raise ParseError('Invalid slice in subscript')
            append([argument, sub[1]])

    return [power, [atom, [NAME, '__guarded_getitem__']],
            [trailer, [LPAR, '('], args, [RPAR, ')'],
             ]
            ]


def dot_munge(ast, i):
    # Munge an attribute access into a function call
    name = ast[i][2][1]
    args = [arglist]
    append = args.append

    a = (factor, (power, (atom, (NAME, '_vars'))))
    a = (argument, (test, (and_test, (not_test, (comparison,
                                                 (expr, (xor_expr, (and_expr, (shift_expr, (arith_expr,
                                                                                            (term, a)))))))))))
    append(a)
    append([COMMA, ','])

    a = ast[:i]
    a = (argument, (test, (and_test, (not_test, (comparison,
                                                 (expr, (xor_expr, (and_expr, (shift_expr, (arith_expr,
                                                                                            (term, (factor, a))))))))))))
    append(a)
    append([COMMA, ','])

    a = (factor, (power, (atom, (STRING, repr(name)))))
    a = (argument, (test, (and_test, (not_test, (comparison,
                                                 (expr, (xor_expr, (and_expr, (shift_expr, (arith_expr,
                                                                                            (term, a)))))))))))
    append(a)

    return [power, [atom, [NAME, '__guarded_getattr__']],
            [trailer, [LPAR, '('], args, [RPAR, ')']],
            ]


def multi_munge(ast):
    # Munge a multiplication into a function call: __guarded_mul__
    args = [arglist]

    append = args.append
    a = (factor, (power, (atom, (NAME, '_vars'))))
    a = (argument, (test, (and_test, (not_test, (comparison,
                                                 (expr, (xor_expr, (and_expr, (shift_expr, (arith_expr,
                                                                                            (term, a)))))))))))
    append(a)
    append([COMMA, ','])

    for a in ast:
        if a[0] == STAR:
            args.append([COMMA, ','])
        else:
            a = (argument, (test, (and_test, (not_test, (comparison,
                                                         (expr, (xor_expr, (and_expr, (shift_expr, (arith_expr,
                                                                                                    (term, a)))))))))))
            append(a)

    return [factor, [power,
                     [atom, [NAME, '__guarded_mul__']],
                     [trailer, [LPAR, '('], args, [RPAR, ')'],
                      ]]]


def compile(src, file_name, ctype):
    if _modern_python:
        if ctype not in ('eval', 'exec'):
            raise ValueError("unsupported compilation mode: %s" % ctype)
        tree = _ast.parse(src, filename=file_name, mode=ctype)

        # Keep access and multiplication operations routed through the
        # evaluator's existing safety guards.
        class GuardedExpression(_ast.NodeTransformer):
            def visit_Attribute(self, node):
                node = self.generic_visit(node)
                return _ast.copy_location(_ast.Call(
                    func=_ast.Name(id='__guarded_getattr__',
                                   ctx=_ast.Load()),
                    args=[_ast.Name(id='_vars', ctx=_ast.Load()), node.value,
                          _ast.Constant(value=node.attr)],
                    keywords=[]), node)

            def visit_Subscript(self, node):
                value = self.visit(node.value)
                subscript = node.slice
                if isinstance(subscript, _ast.Slice):
                    if subscript.step is not None:
                        raise ParseError('slice steps are not supported')
                    args = [_ast.Name(id='_vars', ctx=_ast.Load()), value]
                    if subscript.lower is not None:
                        args.append(self.visit(subscript.lower))
                    if subscript.upper is not None:
                        if subscript.lower is None:
                            args.append(_ast.Constant(value=0))
                        args.append(self.visit(subscript.upper))
                    return _ast.copy_location(_ast.Call(
                        func=_ast.Name(id='__guarded_getslice__',
                                       ctx=_ast.Load()),
                        args=args, keywords=[]), node)
                return _ast.copy_location(_ast.Call(
                    func=_ast.Name(id='__guarded_getitem__',
                                   ctx=_ast.Load()),
                    args=[_ast.Name(id='_vars', ctx=_ast.Load()), value,
                          self.visit(subscript)],
                    keywords=[]), node)

            def visit_BinOp(self, node):
                node = self.generic_visit(node)
                if isinstance(node.op, _ast.Mult):
                    return _ast.copy_location(_ast.Call(
                        func=_ast.Name(id='__guarded_mul__',
                                       ctx=_ast.Load()),
                        args=[_ast.Name(id='_vars', ctx=_ast.Load()),
                              node.left, node.right],
                        keywords=[]), node)
                return node

        tree = GuardedExpression().visit(tree)
        _ast.fix_missing_locations(tree)
        return compile_ast(tree, file_name, ctype)

    if ctype == 'eval':
        ast = parser.expr(src)
    elif ctype == 'exec':
        ast = parser.suite(src)
    l = ast2list(ast)
    l = munge(l)
    ast = sequence2ast(l)
    return parser.compileast(ast, file_name)


def compile_ast(tree, file_name, ctype):
    return _builtins.compile(tree, file_name, ctype)
