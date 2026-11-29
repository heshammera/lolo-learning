import base64
import io
import unittest
import zipfile
from runtime.admin_backend.source_import import extract, inspect_source, SourceError, MAX_BYTES

class SourceImportTests(unittest.TestCase):
    def test_docx_order_arabic_table_and_worker(self):
        from docx import Document
        d=Document()
        d.add_heading("الوحدة الأولى",1)
        d.add_paragraph("النبات يحتاج الماء.")
        table=d.add_table(rows=1,cols=2)
        table.cell(0,0).text="السؤال"
        table.cell(0,1).text="الإجابة"
        d.add_paragraph("الدرس التالي")
        f=io.BytesIO()
        d.save(f)
        result=inspect_source("docx",base64.b64encode(f.getvalue()).decode())
        self.assertEqual([b["kind"] for b in result["blocks"]],["heading","paragraph","table-row","paragraph"])
        self.assertEqual(result["blocks"][0]["text"],"الوحدة الأولى")
        self.assertEqual(result["blocks"][2]["text"],"السؤال | الإجابة")
        self.assertEqual(result["blocks"][2]["ref"],"block:3/row:1")
        self.assertEqual(result["blocks"][2]["cells"],["السؤال","الإجابة"])
        self.assertIn("TABLE_LAYOUT_REVIEW",result["blocks"][2]["flags"])
        self.assertEqual(result["blocks"][0]["style"],"Heading 1")
        self.assertTrue(result["reviewRequired"])
    def test_blank_pdf_flagged(self):
        from pypdf import PdfWriter
        w=PdfWriter()
        w.add_blank_page(width=200,height=200)
        f=io.BytesIO()
        w.write(f)
        result=extract("pdf",f.getvalue())
        self.assertIn("NO_EXTRACTABLE_TEXT",result["warnings"])
        self.assertIn("POSSIBLE_SCAN_OR_LOW_TEXT",result["warnings"])
        self.assertEqual(result["blocks"][0]["ref"],"page:1")
        self.assertIn("POSSIBLE_SCAN_OR_LOW_TEXT",result["blocks"][0]["flags"])
    def test_pdf_page_batches_and_limits(self):
        from pypdf import PdfWriter
        w=PdfWriter()
        for _ in range(51):w.add_blank_page(width=200,height=200)
        f=io.BytesIO();w.write(f)
        a=extract("pdf",f.getvalue(),1)
        b=extract("pdf",f.getvalue(),26)
        c=extract("pdf",f.getvalue(),51)
        self.assertEqual((a["totalPages"],a["nextPage"],b["nextPage"],c["nextPage"]),(51,26,51,None))
        self.assertEqual((len(a["blocks"]),len(b["blocks"]),len(c["blocks"])),(25,25,1))
        self.assertEqual(c["blocks"][0]["ref"],"page:51")
    def test_200_page_boundary(self):
        from pypdf import PdfWriter
        w=PdfWriter()
        for _ in range(200):w.add_blank_page(width=200,height=200)
        f=io.BytesIO();w.write(f)
        result=extract("pdf",f.getvalue(),176)
        self.assertEqual(result["totalPages"],200)
        self.assertEqual(len(result["blocks"]),25)
        self.assertEqual(result["blocks"][-1]["ref"],"page:200")
        self.assertIsNone(result["nextPage"])
        w.add_blank_page(width=200,height=200)
        f=io.BytesIO();w.write(f)
        with self.assertRaisesRegex(SourceError,"PAGE_LIMIT"):extract("pdf",f.getvalue())
    def test_invalid_and_expanded_archive(self):
        with self.assertRaises(SourceError):
            inspect_source("pdf","!!!")
        with self.assertRaises(SourceError):
            extract("pdf",b"x"*(MAX_BYTES+1))
        f=io.BytesIO()
        with zipfile.ZipFile(f,"w",compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml","x")
            z.writestr("word/document.xml","x"*68000000)
        with self.assertRaisesRegex(SourceError,"ARCHIVE_LIMIT"):
            extract("docx",f.getvalue())
