MATCH(g: gene) WHERE exists(g.embedding)
WITH {item: id(g), weights: g.embedding} as userData
WITH collect(userData) as data
CALL algo.similarity.cosine(data, {write: true, writeBatchSize: 10000})
YIELD nodes, p50, p75, p90, p99, p999, p100
RETURN nodes, p50, p75, p90, p99, p999, p100
//CALL algo.similarity.cosine.stream(data)
//YIELD item1, item2, similarity
//RETURN item1, item2, similarity
