from venturegraph.adapters.outbound.web import read_page

HTML = """<html><head><title>Trade finance</title></head><body><article>
<h1>Reimagining trade finance with AI</h1>
<p>Working in partnership with <a href="https://www.anz.com/institutional/">ANZ</a>,
<a href="https://www.business.hsbc.com/">HSBC</a>, and Lloyds, the vendor has built a
technology proof-of-concept that shows how agents could transform trade workflows for
banks that still process paper documents every single day across many markets.</p>
<p>The team spent months working with trade operations staff to understand the documents,
the checks and the exceptions that slow down every letter of credit in the industry.</p>
</article></body></html>"""


def test_page_keeps_the_links_in_its_text():
    page = read_page(HTML)
    assert "partnership with ANZ" in page.text
    assert page.links == (
        ("ANZ", "https://www.anz.com/institutional/"),
        ("HSBC", "https://www.business.hsbc.com/"),
    )
