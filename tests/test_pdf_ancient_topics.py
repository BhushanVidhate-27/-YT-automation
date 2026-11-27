"""The supplied PDF is the sole source of allowed episode topics."""
import unittest
from pdf_ancient_topics import PDF_TOPICS,premises

class PdfTopicTests(unittest.TestCase):
    def test_exact_ten_distinct_topics_partitioned(self):
        a,b=list(premises("v1")),list(premises("v2"))
        self.assertEqual(len(PDF_TOPICS),10)
        self.assertEqual(len(a),5)
        self.assertEqual(len(b),5)
        self.assertTrue({x["id"] for x in a}.isdisjoint({x["id"] for x in b}))
        self.assertEqual({x["topic"] for x in a+b},{x[0] for x in PDF_TOPICS})
        self.assertTrue(all(x["genre"]=="pdf-ancient-history" and x["source_urls"] for x in a+b))
    def test_does_not_invent_a_first_person(self):
        self.assertIn("unknown",PDF_TOPICS[2][1])
        self.assertIn("cannot be identified",PDF_TOPICS[4][1])
    def test_topic_order(self):
        self.assertEqual(list(premises("v1"))[0]["pdf_topic_number"],1)
        self.assertEqual(list(premises("v2"))[0]["pdf_topic_number"],2)
