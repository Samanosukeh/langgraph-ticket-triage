import unittest
from pathlib import Path

from src.agent import TicketTriagePipeline


SAMPLE_FILE = Path(__file__).parent / "docs_sample" / "doc_sample.txt"
SAMPLE_DOCUMENT = SAMPLE_FILE.read_text(encoding="utf-8")
EXPECTED_MIN_TICKETS = 8


class TestTicketTriagePipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pipeline = TicketTriagePipeline()

    def test_01_process_document_returns_result(self):
        """Pipeline executes and returns a result dict."""
        result = self.pipeline.process_document(SAMPLE_DOCUMENT, document_id=1)
        self.assertIsInstance(result, dict)

    def test_02_tickets_are_extracted(self):
        """The initial extractor separates all tickets from a single long document."""
        result = self.pipeline.process_document(SAMPLE_DOCUMENT, document_id=2)
        tickets_raw = result.get("tickets_raw", [])
        self.assertGreaterEqual(
            len(tickets_raw),
            EXPECTED_MIN_TICKETS,
            f"Expected at least {EXPECTED_MIN_TICKETS} extracted tickets, got {len(tickets_raw)}.",
        )
        print(f"\n[OK] {len(tickets_raw)} ticket(s) extracted from doc_sample.txt")

    def test_03_tickets_are_processed(self):
        """All extracted tickets are delivered to subgraphs and processed."""
        result = self.pipeline.process_document(SAMPLE_DOCUMENT, document_id=3)
        tickets_raw = result.get("tickets_raw", [])
        tickets_processed = result.get("tickets_processed", [])
        self.assertGreater(len(tickets_processed), 0, "No ticket was processed.")
        self.assertEqual(
            len(tickets_processed),
            len(tickets_raw),
            "Mismatch between extracted and processed tickets.",
        )
        print(f"\n[OK] {len(tickets_processed)} ticket(s) fully processed via subgraphs")

    def test_04_processed_tickets_have_required_fields(self):
        """Each processed ticket contains all required triage fields."""
        required = [
            "id",
            "document_id",
            "summary",
            "request_type",
            "category",
            "impact",
            "urgency",
            "priority",
            "assigned_queue",
            "description",
            "metadata",
        ]

        result = self.pipeline.process_document(SAMPLE_DOCUMENT, document_id=4)
        tickets_processed = result.get("tickets_processed", [])
        for ticket in tickets_processed:
            for field in required:
                self.assertIn(
                    field,
                    ticket,
                    f"Field '{field}' missing from ticket: {ticket.get('id')}",
                )

    def test_05_tickets_have_valid_type(self):
        """Each processed ticket has a valid request_type and priority."""
        result = self.pipeline.process_document(SAMPLE_DOCUMENT, document_id=5)
        tickets_processed = result.get("tickets_processed", [])
        for ticket in tickets_processed:
            self.assertIn(
                ticket.get("request_type"),
                ("incident", "request"),
                f"Invalid request_type '{ticket.get('request_type')}' for ticket {ticket.get('id')}",
            )
            self.assertIn(
                ticket.get("priority"),
                ("P1", "P2", "P3", "P4"),
                f"Invalid priority '{ticket.get('priority')}' for ticket {ticket.get('id')}",
            )
            print(
                f"  [{ticket['id']}] request_type={ticket['request_type']}, "
                f"priority={ticket['priority']}, category={ticket.get('category', '')[:60]}"
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
