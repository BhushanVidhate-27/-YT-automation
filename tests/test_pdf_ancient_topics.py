"""The supplied PDF is the sole source of allowed episode topics."""
import unittest
from unittest.mock import patch
import cartoon_fiction as fiction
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
    @patch.dict("os.environ", {"PDF_TOPIC_MODE":"true"})
    def test_exhaustion_only_when_both_partitions_are_reserved_or_used(self):
        a,b=list(premises("v1")),list(premises("v2"))
        reserved={s["id"] for s in a+b[:-1]}
        self.assertEqual(fiction.available_premises("v1",reserved,set()),b[-1:])
        used={fiction.normalized(b[-1]["topic"])}
        with patch.object(fiction,"ask") as writer:
            with self.assertRaisesRegex(fiction.ShortsTopicExhausted,"all 10 approved topics"):
                fiction.plan("v1",reserved,used)
            writer.assert_not_called()

    @patch.dict("os.environ", {"PDF_TOPIC_MODE":"true"})
    def test_available_primary_topic_keeps_partition(self):
        self.assertEqual(fiction.available_premises("v1",set(),set()),list(premises("v1")))
