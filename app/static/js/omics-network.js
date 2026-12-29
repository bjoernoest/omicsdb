/*
 * Shared Cytoscape.js (2.x) setup for the OmicsDB network views:
 * gene page, bulk network, network alignment and the GO enrichment graph.
 *
 *   omicsNetwork({container: '#cy', elements: {...}, layout: 'cose', directed: false})
 *
 * Styling values (faveColor, faveShape, width, height, strength, faveLine) are set
 * server side in app/utils/generate_network.py. The network menu
 * (templates/data/network_menu.html) calls omicsLayout() and omicsExport().
 */
(function (window, $) {
    'use strict';

    var LAYOUTS = {
        cose: {
            name: 'cose', animate: true, componentSpacing: 100, nodeRepulsion: 400000,
            edgeElasticity: 100, nestingFactor: 5, gravity: 80, numIter: 1000,
            initialTemp: 200, coolingFactor: 0.95, minTemp: 1.0, padding: 30
        },
        grid: {name: 'grid', padding: 30},
        circle: {name: 'circle', padding: 30},
        concentric: {
            name: 'concentric', padding: 30,
            concentric: function () { return this.data('query') ? 10 : (this.degree ? this.degree() : 1); },
            levelWidth: function () { return 2; }
        },
        breadthfirst: {name: 'breadthfirst', directed: true, padding: 30, spacingFactor: 1.25}
    };

    function layoutOptions(name) {
        return $.extend({}, LAYOUTS[name] || {name: name});
    }

    function runLayout(cy, name) {
        var layout = cy.layout(layoutOptions(name));
        // Cytoscape 2.x runs the layout immediately; 3.x returns a layout to run.
        if (layout && typeof layout.run === 'function' && layout !== cy) {
            layout.run();
        }
    }

    function stylesheet(directed) {
        return cytoscape.stylesheet()
            .selector('.multiline-auto')
            .css({'text-wrap': 'wrap', 'text-max-width': 90})
            // Defaults first; data mappings only where the data exists (2.x throws otherwise).
            .selector('node')
            .css({
                'content': 'data(name)',
                'text-valign': 'center',
                'font-family': 'Arial',
                'font-size': 12,
                'width': 60,
                'height': 60,
                'shape': 'ellipse',
                'background-color': '#555555',
                'text-outline-width': 2,
                'text-outline-color': '#555555',
                'color': '#FFF'
            })
            .selector('node[label]').css({'content': 'data(label)'})
            .selector('node[width]').css({'width': 'data(width)'})
            .selector('node[height]').css({'height': 'data(height)'})
            .selector('node[faveShape]').css({'shape': 'data(faveShape)'})
            .selector('node[faveColor]').css({
                'background-color': 'data(faveColor)',
                'text-outline-color': 'data(faveColor)'
            })
            .selector(':parent')   // compound parents (species in the alignment view)
            .css({
                'content': 'data(label)',
                'text-valign': 'top',
                'text-outline-width': 0,
                'color': '#333',
                'background-color': '#F4F4F4',
                'border-width': 1,
                'border-color': '#BBBBBB',
                'padding-top': '20px', 'padding-left': '20px',
                'padding-bottom': '20px', 'padding-right': '20px'
            })
            .selector(':selected')
            .css({'border-width': 3, 'border-color': '#000'})
            .selector('edge')
            .css({
                'curve-style': 'bezier',
                'line-color': '#888888',
                'line-style': 'solid',
                'width': 3,
                'opacity': 0.666,
                'target-arrow-shape': directed ? 'triangle' : 'none',
                'target-arrow-color': '#888888'
            })
            .selector('edge[faveColor]').css({
                'line-color': 'data(faveColor)',
                'target-arrow-color': 'data(faveColor)'
            })
            .selector('edge[faveLine]').css({'line-style': 'data(faveLine)'})
            .selector('edge[strength]').css({'width': 'data(strength)'})
            .selector('edge:selected')
            .css({'opacity': 1});
    }

    function escapeHtml(text) {
        return String(text === undefined || text === null ? '' : text)
            .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;');
    }

    function infoBox($container) {
        var $box = $('<div class="omics-net-info"></div>').css({
            position: 'absolute', right: '10px', top: '10px', 'z-index': 1000,
            background: 'rgba(255,255,255,0.95)', border: '1px solid #ccc', 'border-radius': '4px',
            padding: '6px 10px', 'font-size': '13px', 'max-width': '320px', display: 'none'
        });
        if ($container.css('position') === 'static') {
            $container.css('position', 'relative');
        }
        $container.append($box);
        return $box;
    }

    function edgeInfo(edge) {
        var d = edge.data();
        var rows = [['From', d.source], ['To', d.target], ['Type', d.rel_type],
                    ['Evidence', d.method], ['Score', d.value]];
        return rows.filter(function (r) { return r[1] !== undefined && r[1] !== null && r[1] !== ''; })
            .map(function (r) { return '<b>' + r[0] + ':</b> ' + escapeHtml(r[1]); }).join('<br>');
    }

    function nodeInfo(node) {
        var d = node.data();
        var html = '<b>' + escapeHtml(d.name) + '</b>';
        if (d['function']) { html += '<br>' + escapeHtml(d['function']); }
        if (d.species_name) { html += '<br><i>' + escapeHtml(d.species_name) + '</i>'; }
        if (d.tf) { html += '<br>TF family: ' + escapeHtml(d.tf); }
        if (d.ec) { html += '<br>' + escapeHtml(d.ec); }
        if (d.pvalue !== undefined && d.pvalue !== null) { html += '<br>q-value: ' + escapeHtml(d.pvalue); }
        if (d.degree !== undefined && d.degree !== null) { html += '<br>Interactions: ' + escapeHtml(d.degree); }
        if (d.href) { html += '<br><a href="' + escapeHtml(d.href) + '">Open page &raquo;</a>'; }
        return html;
    }

    function download(filename, href) {
        var a = document.createElement('a');
        a.href = href;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
    }

    function downloadText(filename, text, mime) {
        var url = URL.createObjectURL(new Blob([text], {type: mime}));
        download(filename, url);
        setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
    }

    window.omicsLayout = function (name) {
        if (window.cy) { runLayout(window.cy, name); }
        return false;
    };

    window.omicsExport = function (format) {
        var cy = window.cy;
        if (!cy) { return false; }
        var base = window.omicsNetworkName || 'omicsdb_network';
        if (format === 'png') {
            download(base + '.png', cy.png({full: true, scale: 2, bg: '#FFFFFF'}));
        } else if (format === 'jpeg' || format === 'jpg') {
            download(base + '.jpg', cy.jpg({full: true, scale: 2, bg: '#FFFFFF'}));
        } else if (format === 'json') {
            var elements = {
                nodes: cy.nodes().map(function (n) { return {data: n.data(), position: n.position()}; }),
                edges: cy.edges().map(function (e) { return {data: e.data()}; })
            };
            downloadText(base + '.cyjs', JSON.stringify({elements: elements}, null, 1), 'application/json');
        } else if (format === 'tsv') {
            var lines = ['source\ttarget\ttype\tevidence\tscore'];
            cy.edges().forEach(function (e) {
                var d = e.data();
                lines.push([d.source, d.target, d.rel_type || '', d.method || '',
                            d.value === undefined || d.value === null ? '' : d.value].join('\t'));
            });
            downloadText(base + '_edges.tsv', lines.join('\n') + '\n', 'text/tab-separated-values');
        }
        return false;
    };

    // Old templates/bookmarklets called these names.
    window.exportPNG = function () { return window.omicsExport('png'); };
    window.exportJPEG = function () { return window.omicsExport('jpeg'); };
    window.exportJSON = function () { return window.omicsExport('json'); };

    window.omicsNetwork = function (options) {
        var $container = $(options.container || '#cy');
        var elements = options.elements || {nodes: [], edges: []};
        var empty = !elements.nodes || elements.nodes.length === 0;
        if ($container.LoadingOverlay) { $container.LoadingOverlay('hide'); }
        if (empty) {
            $container.css('height', 'auto').html(
                '<div class="alert alert-info m-3">' +
                escapeHtml(options.emptyMessage || 'No interactions found for this query.') + '</div>');
            return null;
        }

        var cy = window.cy = cytoscape({
            container: $container[0],
            style: stylesheet(options.directed),
            elements: elements,
            layout: layoutOptions(options.layout || 'cose'),
            ready: function () {
                if ($container.LoadingOverlay) { $container.LoadingOverlay('hide'); }
            }
        });
        if (cy.panzoom) { cy.panzoom({}); }
        if (options.labelColor) {
            cy.style().selector('node').css({'color': options.labelColor, 'text-outline-width': 0}).update();
        }

        var $info = infoBox($container);
        cy.on('tap', 'edge', function () { $info.html(edgeInfo(this)).show(); });
        cy.on('tap', 'node', function () {
            if (options.navigateOnTap && this.data('href')) {
                location.href = this.data('href');
                return;
            }
            $info.html(nodeInfo(this)).show();
        });
        cy.on('tap', function (evt) {
            if (evt.cyTarget === cy) { $info.hide(); }
        });

        if (cy.cxtmenu) {
            cy.cxtmenu({
                selector: 'node',
                commands: [{
                    content: 'Open page',
                    select: function (ele) {
                        if (ele.data('href')) { location.href = ele.data('href'); }
                    }
                }, {
                    content: 'Neighbours',
                    select: function (ele) {
                        cy.elements().unselect();
                        ele.neighborhood().add(ele).select();
                    }
                }, {
                    content: 'Hide',
                    select: function (ele) { cy.remove(ele); $info.hide(); }
                }]
            });
        }
        return cy;
    };
})(window, jQuery);
