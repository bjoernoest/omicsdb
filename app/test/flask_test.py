import unittest

from app import create_app


class ConfigTests(unittest.TestCase):

    def setUp(self):
        app = create_app('settings')
        app.testing = True
        self.app = app.test_client()

    def test_app_is_development(self):
        self.assertFalse(
            self.app.application.config['SECRET_KEY'] is 'secret_key')
        self.assertTrue(self.app.application.config['DEBUG'] is True)

    def test_index(self):
        r = self.app.get('/')
        self.assertEqual(r.status_code, 200)

    def test_about(self):
        r = self.app.get('/about/')
        self.assertEqual(r.status_code, 200)

    def test_help(self):
        r = self.app.get('/help/')
        self.assertEqual(r.status_code, 200)

# api    def test_help(self):
    def test_api_coexpression(self):
        r = self.app.get('/coexpression/{accession}')
        self.assertEqual(r.status_code, 200)

    def test_api_db_kingdom(self):
        r = self.app.get('/db_kingdom')
        self.assertEqual(r.status_code, 200)

    def test_api_domain(self):
        r = self.app.get('/domain/{domain_id}')
        self.assertEqual(r.status_code, 200)

    def test_api_fulltext(self):
        r = self.app.get('/fulltext/{accession}')
        self.assertEqual(r.status_code, 200)

    def test_api_gene_publications(self):
        r = self.app.get('/gene/{accession}/publications')
        self.assertEqual(r.status_code, 200)

    def test_api_gene_domain(self):
        r = self.app.get('/gene/{id}/domain')
        self.assertEqual(r.status_code, 200)

    def test_api_gene_reaction(self):
        r = self.app.get('/gene/{tax_id}/{gene_id}/reaction')
        self.assertEqual(r.status_code, 200)

    def test_api_gene_gff(self):
        r = self.app.get('/gene/{tax_id}/{accession}/gff')
        self.assertEqual(r.status_code, 200)

    def test_api_gene_go(self):
        r = self.app.get('/gene/{tax_id}/{accession}/go')
        self.assertEqual(r.status_code, 200)

    def test_api_gene_orthologs(self):
        r = self.app.get('/gene/{tax_id}/{accession}/orthologs')
        self.assertEqual(r.status_code, 200)

    def test_api_gene_sequence(self):
        r = self.app.get('/gene/{tax_id}/{accession}/{seq_type}')
        self.assertEqual(r.status_code, 200)

    def test_api_get_samples(self):
        r = self.app.get('/getSamples/{id}')
        self.assertEqual(r.status_code, 200)

    def test_api_goenrichment(self):
        r = self.app.get('/goEnrichment/{geneList}')
        self.assertEqual(r.status_code, 200)

    def test_api_list_add(self):
        r = self.app.get('/list/add_to/{list_id}/{accession}/')
        self.assertEqual(r.status_code, 200)

    def test_api_list_create(self):
        r = self.app.get('/list/create/{list_name}/')
        self.assertEqual(r.status_code, 200)

    def test_api_list_view(self):
        r = self.app.get('/list/view/{list_id}/')
        self.assertEqual(r.status_code, 200)

    def test_api_network(self):
        r = self.app.get('/network/{tax_id}/{accession}')
        self.assertEqual(r.status_code, 200)

    def test_api_ontology(self):
        r = self.app.get('/ontology/{query}')
        self.assertEqual(r.status_code, 200)

    def test_api_ortholog(self):
        r = self.app.get('/ortholog')
        self.assertEqual(r.status_code, 200)

    def test_api_ortholog_id(self):
        r = self.app.get('/ortholog/{id}')
        self.assertEqual(r.status_code, 200)

    def test_api_ql(self):
        r = self.app.get('/ql/{tax_id}{gene_list}')
        self.assertEqual(r.status_code, 200)

    def test_api_search(self):
        r = self.app.get('/search')
        self.assertEqual(r.status_code, 200)

    def test_api_search_gid(self):
        r = self.app.get('/search/{gid}/{id}')
        self.assertEqual(r.status_code, 200)

    def test_api_species(self):
        r = self.app.get('/species')
        self.assertEqual(r.status_code, 200)

    def test_api_species_id(self):
        r = self.app.get('/species/{id}/')
        self.assertEqual(r.status_code, 200)

    def test_api_species_id_accession(self):
        r = self.app.get('/species/{tax_id}/{accession}')
        self.assertEqual(r.status_code, 200)

    def test_api_publications(self):
        r = self.app.get('/{accession}/publications/')
        self.assertEqual(r.status_code, 200)

    def test_api_sra(self):
        r = self.app.get('/{tax_id}/get_sra')
        self.assertEqual(r.status_code, 200)

    def test_api_samples(self):
        r = self.app.get('/{tax_id}/samples')
        self.assertEqual(r.status_code, 200)

    def test_api_gene_ontology(self):
        r = self.app.get('/{accession}/ontology')
        self.assertEqual(r.status_code, 200)

    def test_api_gene_orthologs(self):
        r = self.app.get('/{tax_id}/{accession}/orthologs')
        self.assertEqual(r.status_code, 200)

    def test_api_species_query(self):
        r = self.app.get('/{tax_id}/{query}')
        self.assertEqual(r.status_code, 200)

    def test_new(self):
        self.assertEqual(2+2, 4)


if __name__ == '__main___':
    unittest.main()
