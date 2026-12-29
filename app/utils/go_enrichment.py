"""GO term enrichment for a gene list."""
import scipy.stats


def go_enrichment_rows(genelist, tax_id):
    """GO terms for a gene list: hypergeometric p-value plus Benjamini-Hochberg q-value.

    Population = all genes of the species, successes = genes annotated with the
    term, draws = size of the submitted gene list, observed = list genes with the term.
    """
    from app.models import bulk  # late import: app.models imports app.utils
    if not genelist:
        return []
    x = bulk(genelist, tax_id).getGO()
    total = bulk(genelist, tax_id).getGeneCount()
    if not x or not total or not total[0]["total_transcripts"]:
        return []
    population = int(total[0]["total_transcripts"])
    list_size = len(set(genelist))
    rows = []
    for i in x:
        observed, annotated = int(i[1]), int(i[2])
        pvalue = scipy.stats.hypergeom.sf(observed - 1, population, annotated, list_size)
        rows.append({"namespace": i["o"]["namespace"],
                     "ontology_counts": observed,
                     "total_counts": annotated,
                     "name": i["o"]["name"],
                     "function": i["o"]["function"],
                     "pvalue": pvalue})
    # Benjamini-Hochberg over all tested terms
    order = sorted(range(len(rows)), key=lambda k: rows[k]["pvalue"])
    running = 1.0
    for rank in range(len(order), 0, -1):
        k = order[rank - 1]
        running = min(running, rows[k]["pvalue"] * len(rows) / rank)
        rows[k]["qvalue"] = running
    for r in rows:
        r["pvalue"] = float("%.3g" % r["pvalue"])
        r["qvalue"] = float("%.3g" % r["qvalue"])
    rows.sort(key=lambda r: r["pvalue"])
    return rows
