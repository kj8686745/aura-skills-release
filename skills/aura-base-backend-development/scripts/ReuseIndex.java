import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.lang.model.element.*;
import javax.lang.model.type.TypeKind;
import javax.tools.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.*;
import java.util.stream.Collectors;

/** Compiler model only. Never load application classes or run processors, builds or generators. */
class ReuseIndex extends TreePathScanner<Void,Void> {
    private final Trees trees;
    private final CompilationUnitTree unit;
    private final String path;
    private String owner, caller = "";
    private boolean deprecated;
    private String typeAnnotations = "";
    private String typePolicy = "";
    private String typeMapping = "";
    private boolean scopeBypass;
    private final PrintWriter output;
    private String source;
    private String classContext="";

    private String sourceSlice(Tree t) {
        long start=position(t), end=trees.getSourcePositions().getEndPosition(unit,t);
        if (start<0 || end<=start) return "";
        try {
            if (source==null) source=unit.getSourceFile().getCharContent(true).toString();
            return source.substring((int)start,(int)end);
        } catch (IOException e) { throw new UncheckedIOException(e); }
    }

    private String memberInfo(Tree tree) {
        long end=trees.getSourcePositions().getEndPosition(unit,tree);
        if (end<=position(tree)) return "";
        try {
            String text=sourceSlice(tree);
            return unit.getLineMap().getLineNumber(end-1)+":"+hash(text.replace("\r\n","\n"))+":"+classContext;
        } catch (NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
    }

    // javac substitutes inferred types after attribution. Inspect original declaration spans
    // for syntax only. Neither initializers nor local names are written to the plan.
    @Override public Void visitVariable(VariableTree tree, Void unused) {
        if (!caller.isEmpty() && position(tree)>=0) {
            String raw=sourceSlice(tree);
            var match=java.util.regex.Pattern.compile("^(?:\\s*final\\s+)?\\s*(var)\\s+"+
                java.util.regex.Pattern.quote(tree.getName().toString())+"(?=\\s*(?:=|$|:|,|\\)))").matcher(raw);
            if (match.find()) try {
                long line=unit.getLineMap().getLineNumber(position(tree)+match.start(1));
                write(output,path,Long.toString(line),"localVar",caller,"","","","false",
                      hash(raw.replace("\r\n","\n")),hash(tree.getName().toString()),
                      Long.toString(position(tree)+match.start(1)));
            } catch (NoSuchAlgorithmException e) {throw new IllegalStateException(e);}
        }
        return super.visitVariable(tree,unused);
    }

    ReuseIndex(Trees trees, CompilationUnitTree unit, String path, PrintWriter output) {
        this.trees = trees;
        this.unit = unit;
        this.path = path;
        this.output = output;
        owner = unit.getPackageName() == null ? "" : unit.getPackageName().toString();
    }

    private long position(Tree tree) {
        return trees.getSourcePositions().getStartPosition(unit, tree);
    }

    private static String policy(ModifiersTree modifiers) {
        return modifiers.getAnnotations().stream()
            .filter(a -> a.getAnnotationType().toString().matches("(.+\\.)?(PreAuthorize|HasPermission|Secured|RequiresPermissions|SaCheckPermission)"))
            .map(Object::toString).collect(Collectors.joining("|"));
    }

    private static String hash(String value) throws NoSuchAlgorithmException {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(value.getBytes(StandardCharsets.UTF_8)));
    }

    private static String mapping(ModifiersTree modifiers) {
        return modifiers.getAnnotations().stream().filter(a -> a.getAnnotationType().toString()
                .matches("(.+\\.)?(Request|Get|Post|Put|Patch|Delete)Mapping"))
                .map(Object::toString).collect(Collectors.joining("|"));
    }

    private static boolean skipsScope(ModifiersTree modifiers) {
        return modifiers.getAnnotations().stream().anyMatch(a -> {
            String name=a.getAnnotationType().toString();
            if (name.matches("(.+\\.)?(IgnoreTenant|TenantIgnore|IgnoreDataPermission)")) return true;
            return name.matches("(.+\\.)?InterceptorIgnore") && a.getArguments().stream()
                    .anyMatch(v -> v.toString().matches("(tenantLine|dataPermission)\\s*=\\s*\"?(true|1|on|yes)\"?"));
        });
    }

    // Only classify expression shapes. Never serialize the operand, format string or value.
    private static boolean sensitive(ExpressionTree arg) {
        if (arg instanceof ParenthesizedTree p) return sensitive(p.getExpression());
        if (arg instanceof TypeCastTree cast) return sensitive(cast.getExpression());
        if (arg instanceof BinaryTree b && b.getKind()==Tree.Kind.PLUS)
            return sensitive(b.getLeftOperand()) || sensitive(b.getRightOperand());
        String key="";
        if (arg instanceof IdentifierTree id) key=id.getName().toString();
        if (arg instanceof MemberSelectTree member) key=member.getIdentifier().toString();
        if (arg instanceof MethodInvocationTree call) {
            if (!call.getArguments().isEmpty()) return false;
            key=call.getMethodSelect() instanceof MemberSelectTree m ? m.getIdentifier().toString()
                    : call.getMethodSelect().toString();
        }
        return !key.matches("(?i).*(masked|hashed|redacted|desensitized).*")
            && key.matches("(?i).*(password|passwd|secret|token|mobile|phone|phoneNumber|idCard|authorization|credential|apiKey)");
    }

    // Follow simple local aliases only. Do not infer validation from the local variable name.
    private ExpressionTree originOfArgument(ExpressionTree arg) {
        TreePath path=new TreePath(getCurrentPath(),arg);
        for (int i=0;i<4 && arg instanceof IdentifierTree;i++) {
            Element symbol=trees.getElement(path);
            if (symbol==null || symbol.getKind()!=ElementKind.LOCAL_VARIABLE) break;
            TreePath decl=trees.getPath(symbol);
            if (decl==null || !(decl.getLeaf() instanceof VariableTree v) || v.getInitializer()==null) break;
            arg=v.getInitializer();
            path=new TreePath(decl,arg);
        }
        return arg;
    }

    private void dailyFacts(MethodInvocationTree call, Set<String> facts) {
        String select=call.getMethodSelect().toString();
        String op=select.substring(select.lastIndexOf('.')+1);
        if (select.matches("(?i)(.*\\.)?(log|logger|auditlog|[a-z0-9_]*logger|System\\.(out|err))\\.(trace|debug|info|warn|error|log|print|println|printf)")) {
            if (call.getArguments().stream().anyMatch(a -> sensitive(a) || sensitive(originOfArgument(a))))
                facts.add("rawLog");
        }
        if (op.matches("(?i)(page|selectPage|findPage|queryPage|listPage|fetchPage|searchPage|limit)")) {
            for (ExpressionTree actual:call.getArguments()) {
                ExpressionTree arg=originOfArgument(actual);
                if (arg instanceof IdentifierTree id && id.getName().toString().matches("(?i)(pageSize|limit|size|rows|perPage)"))
                    facts.add("directSize");
                if (arg instanceof MethodInvocationTree nested && nested.getMethodSelect().toString()
                        .matches("(?i).+\\.(get)?(pageSize|limit|size|perPage)")) facts.add("directSize");
            }
        }
        if (op.matches("setConnectTimeout|setReadTimeout|setRequestTimeout|setSoTimeout")
                && call.getArguments().size()==1 && call.getArguments().get(0) instanceof LiteralTree lit
                && lit.getValue() instanceof Number n && n.longValue()==0) facts.add("zeroTimeout");
        if (op.matches("newInputStream|newOutputStream|newBufferedReader|newBufferedWriter|lines|walk|list|openStream")) {
            TreePath parent=getCurrentPath().getParentPath();
            Tree next=parent.getLeaf();
            if (next instanceof ReturnTree) return;
            if (next instanceof VariableTree var && parent.getParentPath().getLeaf() instanceof TryTree t
                    && t.getResources().contains(var)) return;
            facts.add("checkClose");
        }
    }

    private boolean imported(String fqcn) {
        return unit.getImports().stream().anyMatch(i -> !i.isStatic() && i.getQualifiedIdentifier().toString().equals(fqcn));
    }

    // Do not keep literal defaults, query text, header values or executable fragments.
    private String annotationName(AnnotationTree a) {
        return a.getAnnotationType().toString().replaceFirst("^.*\\.","");
    }

    private String httpParameter(VariableTree p,Set<String> facts) {
        String name=p.getName().toString();
        var attributes=new TreeMap<String,String>();
        boolean implicit=true;
        for (AnnotationTree a:p.getModifiers().getAnnotations()) {
            String kind=annotationName(a);
            if (!kind.matches("RequestParam|PathVariable|RequestHeader|CookieValue|RequestPart|RequestBody|ModelAttribute")) {
                attributes.put(kind,a.toString());
                continue;
            }
            implicit=false;
            var args=new TreeMap<String,String>();
            for (ExpressionTree entry:a.getArguments()) {
                String key=entry instanceof AssignmentTree assign ? assign.getVariable().toString() : "value";
                ExpressionTree v=entry instanceof AssignmentTree assign ? assign.getExpression() : entry;
                if (key.equals("value")) key="name";
                if (key.equals("name") && v instanceof LiteralTree lit && lit.getValue() instanceof String label && !label.isBlank())
                    name=label;
                if (args.put(key,v.toString())!=null) facts.add("httpAmbiguous");
            }
            if (kind.equals("RequestBody")) name="";
            else if (!args.containsKey("name") || args.get("name").equals("\"\"")) {
                facts.add("httpInferred");
                facts.add("httpNames");
            }
            attributes.put(kind,args.toString());
        }
        if (implicit) {
            facts.add("httpInferred");
            if (p.getType().toString().matches("(.+\\.)?(String|Integer|Long|Boolean|Double|Float|Short|Byte|BigDecimal|UUID|int|long|boolean|double|float|short|byte)(\\[\\])?"))
                facts.add("httpNames");
        }
        return p.getType()+"|"+name+"|"+attributes;
    }

    private static List<ExpressionTree> results(MethodTree method) {
        var expressions=new ArrayList<ExpressionTree>();
        new TreeScanner<Void,Void>() {
            @Override public Void visitClass(ClassTree c,Void v) {return null;}
            @Override public Void visitLambdaExpression(LambdaExpressionTree t,Void v) {return null;}
            @Override public Void visitReturn(ReturnTree t,Void v) {expressions.add(t.getExpression());return null;}
        }.scan(method.getBody(),null);
        return expressions;
    }

    // A bound must apply before materialisation, on the returned query itself.
    private static String exportBound(MethodTree method,List<ExpressionTree> expressions,Set<String> facts) {
        if (method.getBody()==null || expressions.size()!=1) return "unknown";
        var body=method.getBody().getStatements();
        ExpressionTree selected=expressions.get(0);
        Long threshold=null;
        // Require exactly the query, overflow check and return of the same list.
        if (body.size()==3 && body.get(0) instanceof VariableTree rows && body.get(1) instanceof IfTree guard &&
            guard.getElseStatement()==null && body.get(2) instanceof ReturnTree ret &&
            ret.getExpression() instanceof IdentifierTree id && id.getName().equals(rows.getName())) {
            ExpressionTree condition=guard.getCondition();
            while (condition instanceof ParenthesizedTree paren) condition=paren.getExpression();
            StatementTree action=guard.getThenStatement();
            if (action instanceof BlockTree block && block.getStatements().size()==1) action=block.getStatements().get(0);
            if (!(condition instanceof BinaryTree test) || test.getKind()!=Tree.Kind.GREATER_THAN ||
                !test.getLeftOperand().toString().equals(rows.getName()+".size()") ||
                !(test.getRightOperand() instanceof LiteralTree bound) || !(bound.getValue() instanceof Number n) ||
                !(action instanceof ThrowTree)) return "unknown";
            threshold=n.longValue();
            selected=rows.getInitializer();
        } else if (body.size()!=1) return "unknown";
        if (!(selected instanceof MethodInvocationTree call)
            || !call.getMethodSelect().toString().matches("[\\w.]+\\.list")
            || call.getArguments().size()!=1 || !(call.getArguments().get(0) instanceof MethodInvocationTree last)
            || !(last.getMethodSelect() instanceof MemberSelectTree sel) || !sel.getIdentifier().contentEquals("last")
            || last.getArguments().size()!=1 || !(last.getArguments().get(0) instanceof LiteralTree lit)
            || !(lit.getValue() instanceof String sql)) return "unknown";
        if (!sql.strip().matches("(?i)LIMIT\\s+[1-9][0-9]{0,8}")) return "unknown";
        String cap=sql.strip().replaceFirst("(?i)LIMIT\\s+","");
        if (threshold!=null) facts.add(threshold>0 && threshold+1==Long.parseLong(cap)
            ?"exportReject:"+threshold:"exportMismatch");
        return cap;
    }

    private static List<String> literalNames(ExpressionTree expr) {
        List<? extends ExpressionTree> items=expr instanceof NewArrayTree a ? a.getInitializers()
            : expr instanceof MethodInvocationTree c && c.getMethodSelect().toString().matches("(java\\.util\\.)?List\\.of")
            ? c.getArguments() : List.of(expr);
        if (items==null || items.isEmpty()) return List.of();
        var names=new LinkedHashSet<String>();
        for (var item:items) {
            if (!(item instanceof LiteralTree literal) || !(literal.getValue() instanceof String value)
                || value.isBlank() || !names.add(value)) return List.of();
        }
        return List.copyOf(names);
    }

    private static boolean sensitiveColumn(String label) {
        return label.replaceAll("[_. -]","").matches("(?i).*(password|passwd|apikey|secretkey|privatekey|accesstoken|refreshtoken|credential|密码|密钥).*");
    }

    private void exportFields(MethodTree method,AnnotationTree ann,Set<String> facts) throws NoSuchAlgorithmException {
        for (var entry:ann.getArguments()) {
            if (!(entry instanceof AssignmentTree assign)) continue;
            String kind=assign.getVariable().toString();
            if (kind.equals("exclude")) facts.add("exportExclude");
            if (!kind.equals("include")) continue;
            var names=literalNames(assign.getExpression());
            if (names.isEmpty()) {facts.add("exportUnknownColumns");continue;}
            if (names.stream().anyMatch(ReuseIndex::sensitiveColumn)) facts.add("exportSensitive");
            facts.add("exportInclude:"+names.size());
            facts.add("exportSchema:"+hash(names.toString()));
            if (method.getReturnType() instanceof ParameterizedTypeTree list && list.getTypeArguments().size()==1) {
                var elem=trees.getElement(TreePath.getPath(getCurrentPath(),list.getTypeArguments().get(0)));
                if (elem instanceof TypeElement type && type.asType().getKind()!=TypeKind.ERROR) {
                    var actual=type.getEnclosedElements().stream().filter(e->e.getKind()==ElementKind.FIELD
                        && !e.getModifiers().contains(Modifier.STATIC))
                        .map(e->e.getSimpleName().toString()).collect(Collectors.toSet());
                    if (actual.containsAll(names)) facts.add("exportMatchedFields");
                }
            }
        }
    }

    private static String positiveLiteral(ExpressionTree tree) {
        if (!(tree instanceof LiteralTree value) || !(value.getValue() instanceof Number n)) return "?";
        return Long.toString(n.longValue());
    }

    private void exportCall(MethodInvocationTree call,Set<String> facts,String target) {
        boolean known=target.matches("net\\.fxft\\.aura\\.common\\.download\\.core\\.(Partitioned|Dynamic)?StreamingExcelExport#(?:<[^>]+>)?(job|dynamicJob|write|writeDynamic)\\(.*");
        String name=call.getMethodSelect().toString();
        if (!known && !name.matches("(.+\\.)?(Partitioned|Dynamic)?StreamingExcelExport\\.(job|dynamicJob|write|writeDynamic)")) return;
        facts.add("exportFactory");
        if (!known) {facts.add("exportUnresolved");return;}
        var args=call.getArguments();
        boolean partition=target.contains("PartitionedStreamingExcelExport#");
        boolean dynamic=target.contains("DynamicStreamingExcelExport#") || target.contains("dynamicJob(") || target.contains("#writeDynamic(");
        facts.add(partition?"exportZip":"exportStream");
        if (args.size()<3) return;
        if (dynamic) {
            facts.add("exportDynamic");
            var names=literalNames(args.get(1));
            if (names.stream().anyMatch(ReuseIndex::sensitiveColumn)) facts.add("exportSensitive");
            if (!names.isEmpty()) facts.add("exportHeaders:"+names.size());
        } else if (args.get(1) instanceof MemberSelectTree literal && literal.getIdentifier().contentEquals("class")) {
            var type=trees.getElement(TreePath.getPath(getCurrentPath(),literal.getExpression()));
            if (type instanceof TypeElement row && row.asType().getKind()!=TypeKind.ERROR) {
                if (row.getSimpleName().toString().endsWith("Entity")) facts.add("exportEntity");
                var fields=row.getEnclosedElements().stream().filter(e->e.getKind()==ElementKind.FIELD &&
                    !e.getModifiers().contains(Modifier.STATIC) && !e.getModifiers().contains(Modifier.TRANSIENT)).toList();
                if (fields.stream().anyMatch(e->sensitiveColumn(e.getSimpleName().toString()))) facts.add("exportSensitive");
                long annotated=fields.stream().filter(e->e.getAnnotationMirrors().stream()
                    .anyMatch(a->a.getAnnotationType().toString().matches("(cn\\.idev|com\\.alibaba)\\.excel\\.annotation\\.ExcelProperty"))).count();
                boolean closed=row.getAnnotationMirrors().stream().anyMatch(a->a.getAnnotationType().toString()
                    .matches("(cn\\.idev|com\\.alibaba)\\.excel\\.annotation\\.ExcelIgnoreUnannotated"));
                if (annotated>0 && (closed || (annotated==fields.size() && row.getSuperclass().toString().equals("java.lang.Object"))))
                    facts.add("exportFields:"+annotated);
            }
        }
        if (args.size()==4 && args.get(3) instanceof NewClassTree config) {
            int n=partition?4:2;
            if (config.getArguments().size()>=n) facts.add("exportCaps:"+config.getArguments().stream().limit(n)
                .map(ReuseIndex::positiveLiteral).collect(Collectors.joining("/")));
        }
        if (args.get(2) instanceof LambdaExpressionTree page && page.getParameters().size()==2) {
            String offset=page.getParameters().get(0).getName().toString(), limit=page.getParameters().get(1).getName().toString();
            new TreeScanner<Void,Void>() {
                @Override public Void visitLambdaExpression(LambdaExpressionTree t,Void v){return null;}
                @Override public Void visitClass(ClassTree t,Void v){return null;}
                @Override public Void visitMethodInvocation(MethodInvocationTree query,Void v) {
                    String method=query.getMethodSelect().toString();
                    if (method.matches("(?i)(.*\\.)?(page|\\w*page\\w*|\\w*batch\\w*|fetch|read|load|query|list|select)")) {
                        var inputs=query.getArguments().stream().map(Object::toString).toList();
                        if (inputs.contains(offset) && inputs.contains(limit) && inputs.indexOf(offset)<inputs.indexOf(limit))
                            facts.add("exportForwards");
                    }
                    if (method.matches("(?i)(.*\\.)?(findAll|selectAll|listAll|selectList|list)") && query.getArguments().isEmpty())
                        facts.add("exportFullRead");
                    return super.visitMethodInvocation(query,v);
                }
            }.scan(page.getBody(),null);
        }
    }

    private void httpFacts(MethodTree method,String route,Set<String> facts) throws NoSuchAlgorithmException {
        String result=method.getReturnType().toString();
        String signature=result+" "+method.getParameters().stream().map(p->p.getType().toString()).collect(Collectors.joining(" "));
        var tokens=java.util.regex.Pattern.compile("[A-Za-z_$][\\w$]*").matcher(signature);
        var names=new TreeSet<String>();
        while (tokens.find()) names.add(tokens.group());
        for (String name:names) if (Character.isUpperCase(name.charAt(0))) facts.add("httpModel:"+name);
        String imports=unit.getImports().stream().map(i->i.getQualifiedIdentifier().toString())
            .filter(i->i.endsWith(".*") || names.contains(i.substring(i.lastIndexOf('.')+1)))
            .sorted().collect(Collectors.joining("|"));
        String params=method.getParameters().stream().map(p->httpParameter(p,facts)).collect(Collectors.joining(";"));
        var wire=new ArrayList<String>();
        boolean excel=false;
        for (AnnotationTree a:method.getModifiers().getAnnotations()) {
            String key=annotationName(a);
            if (key.matches("ResponseExcel|ResponseStatus|ResponseBody|JsonView|JsonFormat|Validated|CrossOrigin"))
                wire.add(a.toString());
            if (key.equals("ResponseExcel")) {
                excel=true;
                exportFields(method,a,facts);
                String fqcn="net.fxft.aura.common.excel.annotation.ResponseExcel";
                if ((a.getAnnotationType().toString().equals(fqcn) || (a.getAnnotationType().toString().equals(key) && imported(fqcn)))
                        && result.matches("(java\\.util\\.)?List<.+>")) facts.add("httpExcel");
            }
        }
        String mapping=hash(typeMapping+"|"+route);
        String mode=Arrays.stream(typeAnnotations.split(","))
                .filter(n->n.matches("(.+\\.)?(RestController|Controller|ResponseBody)")).sorted().collect(Collectors.joining("|"));
        if (facts.contains("httpExcel")) facts.add("httpCarrier:"+hash(result+"|"+imports+"|"+mode+"|"+
            wire.stream().filter(x->!x.matches("@(.+\\.)?ResponseExcel.*")).collect(Collectors.joining("|"))));
        String response=hash(result+"|"+wire+"|"+imports+"|"+mode+"|"+facts.contains("httpExcel"));
        facts.add("httpMapping:"+mapping);
        facts.add("httpResponse:"+response);
        facts.add("httpParameters:"+hash(params));
        facts.add("contract:"+hash(mapping+"|"+response+"|"+params));
        List<ExpressionTree> expressions=results(method);
        if (excel) facts.add("httpLimit:"+exportBound(method,expressions,facts));
        if (!excel && result.equals("R") && imported("net.fxft.aura.common.core.util.R")) {
            if (expressions.size()==1 && expressions.get(0) instanceof MethodInvocationTree r &&
                r.getMethodSelect().toString().equals("R.ok") && r.getArguments().size()==1 &&
                r.getArguments().get(0) instanceof MethodInvocationTree payload) {
                facts.add("httpEnvelope:"+hash(payload.getMethodSelect().toString()+"|"+payload.getArguments().size()));
            } else facts.add("httpOpaque");
        }
    }

    private String methodFacts(MethodTree method) throws NoSuchAlgorithmException {
        var facts=new LinkedHashSet<String>();
        for (var a:method.getModifiers().getAnnotations())
            if (a.getAnnotationType().toString().matches("(.+\\.)?ResponseExcel") && position(a)>=0)
                facts.add("exportLine:"+unit.getLineMap().getLineNumber(position(a)));
        // A private callback cannot escape if every reference is a direct getAsBoolean call.
        if (method.getModifiers().getFlags().contains(Modifier.PRIVATE)) {
            for (int i=0;i<method.getParameters().size();i++) {
                var parameter=method.getParameters().get(i);
                if (!parameter.getType().toString().matches("(java.util.function.)?BooleanSupplier")) continue;
                int[] usage={0,0};
                new TreePathScanner<Void,Void>() {
                    @Override public Void visitIdentifier(IdentifierTree id,Void v) {
                        if (!id.getName().equals(parameter.getName())) return null;
                        usage[0]++;
                        var parent=getCurrentPath().getParentPath();
                        if (!(parent.getLeaf() instanceof MemberSelectTree sel) ||
                                !sel.getIdentifier().contentEquals("getAsBoolean") ||
                                !(parent.getParentPath().getLeaf() instanceof MethodInvocationTree)) return null;
                        for (var p=parent;p!=null && p.getLeaf()!=method;p=p.getParentPath())
                            if (p.getLeaf() instanceof LambdaExpressionTree || p.getLeaf() instanceof ClassTree) return null;
                        usage[1]++;
                        return null;
                    }
                }.scan(new TreePath(getCurrentPath(),method.getBody()),null);
                if (usage[0]>0 && usage[0]==usage[1]) facts.add("syncCallback:"+i);
            }
        }
        if (method.getBody()!=null && method.getBody().getStatements().stream()
                .anyMatch(t -> !(t instanceof ReturnTree) && t.getKind()!=Tree.Kind.EXPRESSION_STATEMENT
                        && t.getKind()!=Tree.Kind.VARIABLE)) facts.add("complexControl");
        if ((typePolicy+"|"+policy(method.getModifiers())).matches("(?is).*(permitAll|anonymous|\\\"true\\\").*"))
            facts.add("openPolicy");
        if (method.getModifiers().getFlags().contains(Modifier.PUBLIC)) facts.add("public");
        // A controller prefix on its class does not expose private helpers as endpoints.
        String route=mapping(method.getModifiers());
        if (!route.isEmpty()) {
            facts.add("mappedEndpoint");
            httpFacts(method,route,facts);
            boolean read=route.contains("GetMapping") || route.contains("RequestMethod.GET");
            if (read) facts.add("httpRead");
            for (VariableTree param:method.getParameters()) {
                List<String> names=param.getModifiers().getAnnotations().stream()
                        .map(a -> a.getAnnotationType().toString().replaceFirst("^.*\\.","")).toList();
                if (!names.contains("RequestBody")) continue;
                if (read) facts.add("getBody");
                if (!names.contains("Valid") && !names.contains("Validated")) facts.add("uncheckedBody");
            }
        }
        if (scopeBypass || skipsScope(method.getModifiers())) facts.add("scopeBypass");
        if (method.getParameters().stream().anyMatch(p -> p.getType().toString().matches("double|float|Double|Float")
                && p.getName().toString().toLowerCase(Locale.ROOT).matches(".*(amount|price|money|balance|fee).*"))) facts.add("floatingMoney");
        new TreeScanner<Void,Void>() {
            private int lambdaDepth;
            @Override public Void visitClass(ClassTree tree, Void v) { return null; }
            @Override public Void visitLambdaExpression(LambdaExpressionTree tree, Void v) {
                lambdaDepth++;
                try {return super.visitLambdaExpression(tree,v);} finally {lambdaDepth--;}
            }
            @Override public Void visitReturn(ReturnTree ret, Void v) {
                if (lambdaDepth==0 && facts.contains("mappedEndpoint") && sensitive(ret.getExpression()))
                    facts.add("sensitiveReturn");
                if (lambdaDepth==0 && ret.getExpression()!=null && ret.getExpression().getKind()==Tree.Kind.NULL_LITERAL
                        && method.getReturnType()!=null) {
                    String type=method.getReturnType().toString().replaceFirst("<.*","").replaceFirst("^.*\\.","");
                    if (type.matches("Optional(Int|Double|Long)?")) facts.add("nullOptional");
                    if (type.matches("List|Set|Collection|Map|Stream")) facts.add("nullCollection");
                }
                return super.visitReturn(ret,v);
            }
            @Override public Void visitCatch(CatchTree tree, Void v) {
                if (tree.getBlock().getStatements().isEmpty()) facts.add("emptyCatch");
                String caught=tree.getParameter().getName().toString();
                new TreeScanner<Void,Void>() {
                    @Override public Void visitClass(ClassTree t, Void unused) {return null;}
                    @Override public Void visitLambdaExpression(LambdaExpressionTree t, Void unused) {return null;}
                    @Override public Void visitCatch(CatchTree t, Void unused) {return null;}
                    @Override public Void visitReturn(ReturnTree t, Void unused) {
                        ExpressionTree expression=t.getExpression();
                        if (expression instanceof MethodInvocationTree call && call.getMethodSelect().toString()
                                .matches("(.+\\.)?(ok|success|succeed)")) facts.add("catchSuccess");
                        if (expression instanceof LiteralTree literal && Boolean.TRUE.equals(literal.getValue()))
                            facts.add("catchSuccess");
                        return super.visitReturn(t,unused);
                    }
                    @Override public Void visitThrow(ThrowTree t, Void unused) {
                        if (t.getExpression() instanceof NewClassTree ctor && ctor.getArguments().stream()
                                .noneMatch(arg -> arg.toString().equals(caught))) facts.add("lostCause");
                        return super.visitThrow(t,unused);
                    }
                    @Override public Void visitMethodInvocation(MethodInvocationTree call, Void unused) {
                        if (call.getMethodSelect().toString().equals(caught+".printStackTrace")) facts.add("printStack");
                        return super.visitMethodInvocation(call,unused);
                    }
                }.scan(tree.getBlock(),null);
                return super.visitCatch(tree,v);
            }
        }.scan(method.getBody(),null);
        return String.join(",",facts);
    }

    private void emit(Tree tree, String kind, String symbol, String type, String target) {
        if (position(tree) < 0) return;
        long line = unit.getLineMap().getLineNumber(position(tree));
        if (kind.equals("method")) {
            // javac renders the parsed method without formatting or comments. Keep only its digest.
            try {
                MethodTree method=(MethodTree)tree;
                String policies=typePolicy+"|"+policy(method.getModifiers());
                write(output, path, Long.toString(line), kind, caller, symbol, type, target,
                      Boolean.toString(deprecated), hash(tree.toString()),
                      typeAnnotations + "," + annotations(method.getModifiers()),
                      policies.equals("|") ? "" : hash(policies), methodFacts(method),memberInfo(method));
            } catch (NoSuchAlgorithmException e) {
                throw new IllegalStateException(e);
            }
        } else if (tree instanceof MethodInvocationTree call) {
            // Only record positions of tenant-shaped arguments, never their values.
            var tenantSlots = new ArrayList<String>();
            var facts = new LinkedHashSet<String>();
            var literalTenantSlots = new ArrayList<String>();
            dailyFacts(call,facts);
            exportCall(call,facts,target);
            if (call.getArguments().size()==1 && call.getMethodSelect().toString().matches("(.+\\.)?(runAsync|supplyAsync)"))
                facts.add("implicitPool");
            Element callee = trees.getElement(getCurrentPath());
            if (callee instanceof ExecutableElement method) {
                if (method.getSimpleName().toString().matches("(?i)(check|permits|can\\w+|require\\w+|assert\\w+|authorize\\w*|check\\w+)")) {
                    if (method.getReturnType().toString().matches("boolean|java.lang.Boolean"))
                        facts.add("booleanCheck");
                    try {
                        facts.add("guardHash:"+hash(call.getArguments().toString()));
                    } catch (NoSuchAlgorithmException e) {throw new IllegalStateException(e);}
                }
                if (method.getSimpleName().toString().matches("require|check|assertAllowed|deny|reject")
                        && call.getArguments().size()>1 && call.getArguments().get(1) instanceof LiteralTree status
                        && status.getValue() instanceof Number n && Set.of(401,403,404).contains(n.intValue()))
                    facts.add("denial:"+n.intValue());
                for (AnnotationMirror a:method.getAnnotationMirrors()) {
                    String typeName=a.getAnnotationType().toString();
                    if (typeName.matches("org\\.apache\\.ibatis\\.annotations\\.(Insert|Update|Delete)(Provider)?"))
                        facts.add("sqlWrite");
                    if (typeName.matches("org\\.apache\\.ibatis\\.annotations\\.Select(Provider)?"))
                        facts.add("sqlRead");
                    // javac resolves constant SQL fragments. Keep only the presence of a bound tenant,
                    // never serialize SQL, parameter values, or annotation text.
                    if (typeName.matches("org\\.apache\\.ibatis\\.annotations\\.(Select|Update|Insert|Delete)")
                            && a.getElementValues().values().stream().anyMatch(v -> v.toString()
                            .matches("(?is).*#\\{\\s*(?:\\w+\\.)*tenant(?:_?(?:id|key|no|code))?\\s*[,}].*")))
                        facts.add("tenantBinding");
                }
                if (getCurrentPath().getParentPath().getLeaf() instanceof ExpressionStatementTree
                        && method.getReturnType().toString().matches("int|long|boolean|java.lang.(Integer|Long|Boolean)"))
                    facts.add("ignoredResult");
                if (call.getMethodSelect() instanceof IdentifierTree || (call.getMethodSelect() instanceof MemberSelectTree sel
                        && sel.getExpression().toString().equals("this"))) {
                    if (method.getEnclosingElement().toString().equals(owner) && method.getAnnotationMirrors().stream()
                            .anyMatch(a -> a.getAnnotationType().toString().matches("(.+\\.)?(DS)?Transactional")))
                        facts.add("selfTransaction");
                }
            }
            if (call.getArguments().isEmpty() || call.getArguments().get(0).getKind()==Tree.Kind.NULL_LITERAL)
                facts.add("noFilter");
            for (int i=0; i<call.getArguments().size(); i++) {
                ExpressionTree arg = call.getArguments().get(i);
                ExpressionTree source=originOfArgument(arg);
                if (source instanceof LiteralTree) facts.add("fixed:"+i);
                if (source instanceof IdentifierTree id) {
                    TreePath parent=getCurrentPath();
                    while(parent!=null && !(parent.getLeaf() instanceof MethodTree)) parent=parent.getParentPath();
                    if (parent!=null && parent.getLeaf() instanceof MethodTree root) {
                        for (int j=0;j<root.getParameters().size();j++)
                            if (root.getParameters().get(j).getName().contentEquals(id.getName()))
                                facts.add("forward:"+i+":"+j);
                    }
                }
                if (source.toString().matches("(?i)(request|payload|dto|form|input|params?|header)\\..*"))
                    facts.add("external:"+i);
                boolean tenantParameter=callee instanceof ExecutableElement m && i<m.getParameters().size()
                    && m.getParameters().get(i).getSimpleName().toString().toLowerCase(Locale.ROOT).matches("tenant(id|code|key|no)?");
                if (tenantParameter) facts.add("tenantArg:"+i);
                if (arg instanceof LiteralTree && callee instanceof ExecutableElement method
                        && i < method.getParameters().size()
                        && method.getParameters().get(i).getSimpleName().toString().toLowerCase(Locale.ROOT)
                             .matches("tenant(id|code|key|no)?")) literalTenantSlots.add(Integer.toString(i));
                String name = arg instanceof IdentifierTree id ? id.getName().toString()
                    : arg instanceof MemberSelectTree member ? member.getIdentifier().toString()
                    : arg instanceof MethodInvocationTree nested ? nested.getMethodSelect().toString() : "";
                if (name.toLowerCase(Locale.ROOT).contains("tenant") || tenantParameter) {
                    if (name.toLowerCase(Locale.ROOT).contains("tenant")) tenantSlots.add(Integer.toString(i));
                    ExpressionTree origin=arg;
                    if (arg instanceof IdentifierTree) {
                        Element variable=trees.getElement(new TreePath(getCurrentPath(),arg));
                        if (variable!=null && trees.getTree(variable) instanceof VariableTree decl && decl.getInitializer()!=null)
                            origin=decl.getInitializer();
                    }
                    if (origin instanceof LiteralTree && !literalTenantSlots.contains(Integer.toString(i)))
                        literalTenantSlots.add(Integer.toString(i));
                    if (origin.toString().matches("(?i).*(request|payload|header|dto|form|param|input).*"))
                        facts.add("tenantInput");
                }
                if (callee instanceof ExecutableElement m && i<m.getParameters().size()
                        && m.getParameters().get(i).getSimpleName().toString().matches("(?i)(user|owner|org|department|dept)Id")
                        && arg.toString().matches("(?i)(request|payload|dto|form|input|params?)\\..*"))
                    facts.add("scopeInput");
            }
            var enclosingCalls = new ArrayList<String>();
            Tree childOfParent=call;
            for (TreePath p=getCurrentPath().getParentPath(); p!=null && !(p.getLeaf() instanceof MethodTree); p=p.getParentPath()) {
                if (p.getLeaf() instanceof TryTree t && !t.getCatches().isEmpty()) facts.add("caught");
                if (p.getLeaf() instanceof BinaryTree bin && (bin.getKind()==Tree.Kind.CONDITIONAL_AND ||
                        bin.getKind()==Tree.Kind.CONDITIONAL_OR) && bin.getRightOperand()==childOfParent)
                    facts.add("shortCircuit");
                if (p.getLeaf() instanceof IfTree test && test.getElseStatement()==null) {
                    ExpressionTree condition=test.getCondition();
                    while (condition instanceof ParenthesizedTree par) condition=par.getExpression();
                    StatementTree denied=test.getThenStatement();
                    if (denied instanceof BlockTree block && block.getStatements().size()==1)
                        denied=block.getStatements().get(0);
                    if (denied instanceof ThrowTree && condition instanceof UnaryTree neg
                            && neg.getKind()==Tree.Kind.LOGICAL_COMPLEMENT && neg.getExpression()==call)
                        facts.add("throwsOnFalse");
                }
                if (p.getLeaf() instanceof IfTree it && it.getCondition()!=childOfParent || p.getLeaf() instanceof ConditionalExpressionTree ||
                        p.getLeaf() instanceof CaseTree || p.getLeaf() instanceof CatchTree) facts.add("conditional");
                if (p.getLeaf() instanceof LambdaExpressionTree lambda) {
                    if (!facts.add("callback")) facts.add("nestedCallback");
                    if (p.getParentPath().getLeaf() instanceof MethodInvocationTree invocation
                            && trees.getElement(p.getParentPath()) instanceof ExecutableElement fn
                            && fn.getEnclosingElement() instanceof TypeElement callbackOwner) {
                        int index=invocation.getArguments().indexOf(lambda);
                        if (index>=0) try {
                            facts.add("callbackArg:"+index+":"+hash(callbackOwner.getQualifiedName()+"#"+fn));
                        } catch (NoSuchAlgorithmException e) {throw new IllegalStateException(e);}
                    }
                }
                if (p.getLeaf() instanceof MethodInvocationTree && trees.getElement(p) instanceof ExecutableElement e)
                    enclosingCalls.add(e.getEnclosingElement() + "#" + e.getSimpleName());
                if (p.getLeaf() instanceof ForLoopTree regular && !regular.getInitializer().contains(childOfParent)
                        || p.getLeaf() instanceof WhileLoopTree
                        || p.getLeaf() instanceof DoWhileLoopTree || p.getLeaf() instanceof EnhancedForLoopTree loop
                        && loop.getStatement()==childOfParent) facts.add("loop");
                childOfParent=p.getLeaf();
            }
            write(output,path,Long.toString(line),kind,caller,symbol,type,target,Boolean.toString(deprecated),
                String.join(",",tenantSlots),String.join(",",enclosingCalls),String.join(",",literalTenantSlots),String.join(",",facts));
        } else if (tree.getKind()==Tree.Kind.RECORD) {
            write(output,path,Long.toString(line),kind,caller,symbol,type,target,Boolean.toString(deprecated),memberInfo(tree),
                Long.toString(position(tree)),Long.toString(trees.getSourcePositions().getEndPosition(unit,tree)));
        } else {
            write(output, path, Long.toString(line), kind, caller, symbol, type, target, Boolean.toString(deprecated));
        }
    }

    private static void write(PrintWriter output, String... fields) {
        // Never emit expression text, arguments, diagnostic excerpts or literal values.
        for (int i=0; i<fields.length; i++)
            fields[i] = Base64.getEncoder().encodeToString(fields[i].getBytes(StandardCharsets.UTF_8));
        output.println(String.join("\t", fields));
    }

    private static String annotations(ModifiersTree modifiers) {
        return modifiers.getAnnotations().stream().map(a -> a.getAnnotationType().toString())
            .collect(Collectors.joining(","));
    }

    private boolean obsolete(ModifiersTree modifiers) {
        return modifiers.getAnnotations().stream().anyMatch(a ->
            Set.of("Deprecated","java.lang.Deprecated").contains(a.getAnnotationType().toString()));
    }

    private static boolean obsolete(Element element) {
        return element.getAnnotationMirrors().stream().anyMatch(a ->
            a.getAnnotationType().toString().equals("java.lang.Deprecated"));
    }

    @Override public Void visitClass(ClassTree tree, Void v) {
        String previous = owner, outer = caller;
        boolean old = deprecated;
        String name = tree.getSimpleName().toString();
        if (name.isEmpty() || !outer.isEmpty()) name += "$local" + position(tree);
        owner = previous.isEmpty() ? name : previous + "." + name;
        String previousAnnotations = typeAnnotations;
        String previousContext=classContext;
        try {
            classContext=hash(previousContext+unit.getImports()+tree.getModifiers()+tree.getExtendsClause()+
                tree.getImplementsClause()+tree.getMembers().stream().filter(t->t instanceof VariableTree)
                .map(Tree::toString).collect(Collectors.joining("|")));
        } catch (NoSuchAlgorithmException e) {throw new IllegalStateException(e);}
        String previousPolicy=typePolicy;
        String previousMapping=typeMapping;
        boolean previousBypass=scopeBypass;
        typeMapping=mapping(tree.getModifiers());
        scopeBypass=skipsScope(tree.getModifiers());
        typePolicy=policy(tree.getModifiers());
        typeAnnotations = annotations(tree.getModifiers());
        caller = "";
        deprecated |= obsolete(tree.getModifiers());
        emit(tree, "definition", owner, "", "");
        for (Tree member : tree.getMembers()) scan(member, v);
        owner = previous;
        typeAnnotations = previousAnnotations;
        classContext=previousContext;
        typePolicy=previousPolicy;
        typeMapping=previousMapping;
        scopeBypass=previousBypass;
        caller = outer;
        deprecated = old;
        return null;
    }

    @Override public Void visitMethod(MethodTree tree, Void v) {
        if (trees.getSourcePositions().getEndPosition(unit,tree) < 0) return null;
        boolean old = deprecated;
        deprecated |= obsolete(tree.getModifiers());
        caller = owner + "#" + tree.getName() + tree.getParameters().stream()
            .map(p -> p.getType().toString().replaceAll("\\s+", ""))
            .collect(Collectors.joining(",", "(", ")"));
        // Expose the same qualified signature as call sites, including uncited interface methods.
        String signature = "";
        if (trees.getElement(getCurrentPath()) instanceof ExecutableElement exec
                && exec.getKind() == ElementKind.METHOD
                && exec.getEnclosingElement() instanceof TypeElement enclosing
                && !enclosing.getQualifiedName().toString().isEmpty()
                && exec.getReturnType().getKind()!=TypeKind.ERROR
                && exec.getParameters().stream().noneMatch(p -> p.asType().getKind()==TypeKind.ERROR)) {
            signature = enclosing.getQualifiedName() + "#" + exec;
        }
        // A private definition is eligible for traversal, never for external reuse.
        boolean internal=tree.getModifiers().getFlags().contains(Modifier.PRIVATE);
        emit(tree, tree.getBody() == null ? "abstract" : "method", tree.getName().toString(),
             internal ? signature : "", internal ? "" : signature);
        scan(tree.getBody(), v);
        caller = "";
        deprecated = old;
        return null;
    }

    @Override public Void visitMethodInvocation(MethodInvocationTree tree, Void v) {
        // Evaluate receiver and argument calls before their enclosing invocation.
        super.visitMethodInvocation(tree,v);
        ExpressionTree select = tree.getMethodSelect();
        if (!caller.isEmpty() && trees.getSourcePositions().getEndPosition(unit, tree) >= 0) {
            String symbol, type = "", target = "";
            if (select instanceof MemberSelectTree access) {
                ExpressionTree receiver = access.getExpression();
                String name = receiver instanceof IdentifierTree id ? id.getName().toString()
                    : receiver instanceof MemberSelectTree m ? m.getIdentifier().toString() : "<expression>";
                symbol = name + "." + access.getIdentifier();
                var mirror = trees.getTypeMirror(new TreePath(new TreePath(getCurrentPath(), select), receiver));
                if (mirror != null && mirror.getKind() == TypeKind.DECLARED) type = mirror.toString();
            } else symbol = select.toString();
            Element method = trees.getElement(getCurrentPath());
            boolean old = deprecated;
            if (method instanceof ExecutableElement exec && exec.getKind()==ElementKind.METHOD
                    && exec.getEnclosingElement() instanceof TypeElement enclosing
                    && enclosing.asType().getKind()!=TypeKind.ERROR) {
                target = enclosing.getQualifiedName() + "#" + exec;
                deprecated |= obsolete(exec) || obsolete(enclosing);
            }
            emit(tree, "call", symbol, type, target);
            deprecated = old;
        }
        return null;
    }

    private static boolean isPublicApi(Element element) {
        for (Element e=element; e instanceof TypeElement; e=e.getEnclosingElement())
            if (!e.getModifiers().contains(Modifier.PUBLIC) || obsolete(e)) return false;
        return true;
    }

    public static void main(String[] args) throws Exception {
        var utf8 = StandardCharsets.UTF_8;
        var compiler = ToolProvider.getSystemJavaCompiler();
        var messages = new DiagnosticCollector<JavaFileObject>();
        var input = new BufferedReader(new InputStreamReader(System.in, utf8));
        var paths = new LinkedHashMap<Path,String>();
        var classpath = new ArrayList<Path>();
        var libraries = new LinkedHashMap<String,String>();
        for (String row; (row=input.readLine())!=null;) {
            String[] fields = row.split("\t");
            String file = new String(Base64.getDecoder().decode(fields[0]),utf8);
            if (fields.length == 1) paths.put(Path.of(file).toAbsolutePath().normalize(),file);
            else if (fields[1].equals("cp")) classpath.add(Path.of(file));
            else libraries.put(file, new String(Base64.getDecoder().decode(fields[1]),utf8));
        }
        try (var manager = compiler.getStandardFileManager(messages,Locale.ROOT,utf8);
             var output = new PrintWriter(new OutputStreamWriter(System.out,utf8))) {
            manager.setLocationFromPaths(StandardLocation.CLASS_PATH, classpath);
            manager.setLocationFromPaths(StandardLocation.SOURCE_PATH, List.of());
            var compilerTask = (JavacTask) compiler.getTask(null,manager,messages,
                List.of("-proc:none","-implicit:none"),null,manager.getJavaFileObjectsFromPaths(paths.keySet()));
            List<CompilationUnitTree> parsed = new ArrayList<>();
            compilerTask.parse().forEach(parsed::add);
            for (var msg : messages.getDiagnostics()) if (msg.getKind()==Diagnostic.Kind.ERROR) {
                // Some legacy archives are readable by Maven but rejected by this JDK's ZIP provider.
                if ("compiler.err.error.reading.file".equals(msg.getCode())) {
                    for (int i=0;i<classpath.size();i++) {
                        Path jar=classpath.get(i);
                        if (Files.isRegularFile(jar) && msg.getMessage(Locale.ROOT).contains(jar.toString()))
                            try (var ignored=FileSystems.newFileSystem(jar,Map.of())) { }
                            catch (java.util.zip.ZipException invalid) {throw new IOException("UnreadableArchive="+i);}
                    }
                }
                throw new IOException("Parse failed: "+msg.getCode()+" line "+msg.getLineNumber());
            }
            compilerTask.analyze();
            for (var unit : parsed) {
                String path = paths.get(Path.of(unit.getSourceFile().toUri()).toAbsolutePath().normalize());
                new ReuseIndex(Trees.instance(compilerTask),unit,path,output).scan(unit,null);
            }
            var elements = compilerTask.getElements();
            for (var entry : libraries.entrySet()) {
                var type = elements.getTypeElement(entry.getKey());
                if (type == null || treesForSource(compilerTask, type) || !isPublicApi(type)) continue;
                for (Element e : type.getEnclosedElements()) {
                    if (!(e instanceof ExecutableElement method) || e.getKind()!=ElementKind.METHOD
                            || !e.getModifiers().contains(Modifier.PUBLIC) || obsolete(e)
                            || method.getReturnType().getKind()==TypeKind.ERROR
                            || method.getParameters().stream().anyMatch(p -> p.asType().getKind()==TypeKind.ERROR)) continue;
                    write(output,entry.getValue(),"0","binary","",method.getSimpleName().toString(),
                          method.getReturnType().toString(),type.getQualifiedName()+"#"+method,"false");
                }
            }
        }
    }

    private static boolean treesForSource(JavacTask task, TypeElement type) {
        return Trees.instance(task).getTree(type) != null;
    }
}
