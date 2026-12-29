"""Turn query results into Cytoscape.js elements.

All network styling (colours, shapes, sizes, edge widths) lives here so the
gene, bulk, alignment and GO views agree with each other and with the legend
in templates/modals/help/network_legend.html.
"""

EDGE_COLORS = {'coexpression': '#439A46',
               'physical': '#E08600',
               'genetic': '#CB171E'}
DEFAULT_EDGE_COLOR = '#888888'
ORTHOLOG_EDGE_COLOR = '#FF0000'

QUERY_COLOR = '#B42F32'
TF_COLOR = '#EBA631'
GENE_COLOR = '#555555'
GO_COLOR = '#CCCCCC'
GO_ANNOTATED_COLOR = '#2E86C1'

# Ortholog groups that mean "no group" and must never be linked to each other.
NO_ORTHOLOG_GROUP = {None, '', 'NONE', 'NO_GROUP'}

# EC top level class -> node shape. Values are stored as e.g. "EC:1 (Oxidoreductases)".
EC_SHAPES = {'1': 'octagon', '2': 'roundrectangle', '3': 'triangle',
             '4': 'rectangle', '5': 'pentagon', '6': 'heptagon'}

# Enrichment colour bands: (upper bound on the p/q-value, colour). Smallest first.
PVALUE_COLORS = [(5e-7, '#F79647'), (5e-6, '#F7A53B'), (5e-5, '#F9B432'),
                 (5e-4, '#FAC527'), (5e-3, '#FBD41C'), (5e-2, '#FEF208')]


def ec_shape(ec):
    """Shape for an EC annotation such as 'EC:3 (Hydrolases)', '3' or '3.1.1.1'."""
    if not ec:
        return None
    ec = str(ec).strip()
    if ec.upper().startswith('EC:'):
        ec = ec[3:].strip()
    return EC_SHAPES.get(ec[:1])


def node_size(degree):
    try:
        degree = float(degree or 0)
    except (TypeError, ValueError):
        degree = 0
    if degree > 100:
        return 150
    if degree > 50:
        return 100
    if degree > 20:
        return 80
    return 50


def edge_width(rel_type, value):
    """Coexpression edges scale with the 1/MR score; other evidence is fixed."""
    if rel_type != 'coexpression':
        return 4
    try:
        value = float(value)
    except (TypeError, ValueError):
        return 1
    if value > 0.9:
        return 10
    if value > 0.5:
        return 6
    if value > 0.3:
        return 3
    return 1


def pvalue_color(pvalue):
    if pvalue is None:
        return None
    for bound, color in PVALUE_COLORS:
        if pvalue <= bound:
            return color
    return None


def short_label(name, function, length=20):
    function = (function or '').strip()
    return name + ("\n" + function[:length] if function else '')


def gene_url(species, name):
    return "/species/%s/%s" % (species, name) if species else None


def gene_network(nodes, edges, query=()):
    """Cytoscape elements for a gene network.

    nodes: dicts with name, function, species, ec, tf, degree (live edge count),
           and optionally transcriptName/locusName/orthologs/species_name.
    edges: dicts with source, target (gene names), rel_type, method, value.
    query: identifiers of the query genes (name, transcript or locus), any case.
    """
    query = {str(q).upper() for q in query}
    elements = {'nodes': [], 'edges': []}
    seen = set()
    for node in nodes:
        name = node.get('name')
        if not name or name in seen:
            continue
        seen.add(name)
        ids = {str(node.get(k)).upper() for k in ('name', 'transcriptName', 'locusName') if node.get(k)}
        is_query = bool(ids & query)
        tf = node.get('tf')
        shape = 'star' if tf else (ec_shape(node.get('ec')) or 'ellipse')
        color = QUERY_COLOR if is_query else (TF_COLOR if tf else GENE_COLOR)
        size = node_size(node.get('degree'))
        elements['nodes'].append({
            'data': {'id': name, 'name': name,
                     'label': short_label(name, node.get('function')),
                     'function': node.get('function') or '',
                     'species': node.get('species'),
                     'species_name': node.get('species_name'),
                     'orthologs': node.get('orthologs'),
                     'tf': tf, 'ec': node.get('ec'),
                     'degree': node.get('degree'),
                     'query': is_query,
                     'width': size, 'height': size,
                     'faveColor': color, 'faveShape': shape,
                     'href': gene_url(node.get('species'), name)},
            'classes': 'multiline-auto'})

    seen_edges = set()
    for edge in edges:
        source, target = edge.get('source'), edge.get('target')
        if source not in seen or target not in seen:
            continue
        rel_type = edge.get('rel_type')
        key = (min(source, target), max(source, target), rel_type, edge.get('method'))
        if key in seen_edges:
            continue
        seen_edges.add(key)
        elements['edges'].append({
            'data': {'source': source, 'target': target,
                     'rel_type': rel_type, 'method': edge.get('method'),
                     'value': edge.get('value'),
                     'faveColor': EDGE_COLORS.get(rel_type, DEFAULT_EDGE_COLOR),
                     'faveLine': 'solid',
                     'strength': edge_width(rel_type, edge.get('value'))}})
    return elements


def generateNetwork(data, bait=(), pvalues=None, **kwargs):
    """Cytoscape elements for a GO term graph.

    data: {"nodes": [Ontology nodes], "edges": [[parent, child], ...]}
    bait: GO ids annotated directly to the submitted genes (drawn blue).
    pvalues: {GO id: p- or q-value}; enriched terms are coloured by band.
    Extra keyword arguments are accepted as GO id -> value for older callers.
    """
    pvalues = dict(pvalues or {}, **kwargs)
    bait = set(bait or ())
    elements = {'nodes': [], 'edges': []}
    seen = set()
    for node in data.get("nodes", []):
        name = node.get("name")
        if not name or name in seen:
            continue
        seen.add(name)
        if node.get('tf'):
            shape = "star"
        else:
            shape = ec_shape(node.get("EC")) or "ellipse"
        color = GO_ANNOTATED_COLOR if name in bait else GO_COLOR
        enriched = pvalue_color(pvalues.get(name))
        if enriched:
            color = enriched
        size = node_size(node.get("degree"))
        elements['nodes'].append({
            'data': {'id': name, 'name': name, 'width': size, 'height': size,
                     'label': short_label(name, node.get('function'), 40),
                     'function': node.get('function') or '',
                     'namespace': node.get('namespace'),
                     'pvalue': pvalues.get(name),
                     'faveColor': color, 'faveShape': shape,
                     'href': '/ontology/' + name},
            'classes': 'multiline-auto'})

    for parent, child in data.get("edges", []):
        if parent["name"] not in seen or child["name"] not in seen:
            continue
        elements['edges'].append({'data': {'source': parent["name"], 'target': child["name"],
                                           'faveColor': '#DDDDDD', 'strength': 4,
                                           'faveLine': 'solid'}})
    return elements
