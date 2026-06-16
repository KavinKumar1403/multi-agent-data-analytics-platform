import os
import re
import json
import logging
import pandas as pd
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from jinja2 import Template

from app.agents.state import AgentState

logger = logging.getLogger("app.agents.report")

class ReportAgent:
    def __init__(self, output_dir: str = "static/reports"):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

    def generate_pdf_report(self, state: AgentState, filename_base: str) -> str:
        """Generate a professional PDF report containing the analysis and data table."""
        pdf_filename = f"{filename_base}.pdf"
        pdf_path = os.path.join(self.output_dir, pdf_filename)
        
        doc = SimpleDocTemplate(
            pdf_path,
            pagesize=letter,
            rightMargin=54, leftMargin=54, topMargin=54, bottomMargin=54
        )
        
        styles = getSampleStyleSheet()
        
        # Custom styles
        title_style = ParagraphStyle(
            'ReportTitle',
            parent=styles['Heading1'],
            fontSize=24,
            leading=28,
            textColor=colors.HexColor('#1e3a8a'),
            spaceAfter=12
        )
        
        subtitle_style = ParagraphStyle(
            'ReportSubtitle',
            parent=styles['Normal'],
            fontSize=10,
            leading=14,
            textColor=colors.HexColor('#4b5563'),
            spaceAfter=20
        )
        
        h2_style = ParagraphStyle(
            'SectionHeader',
            parent=styles['Heading2'],
            fontSize=14,
            leading=18,
            textColor=colors.HexColor('#0f172a'),
            spaceBefore=14,
            spaceAfter=6,
            keepWithNext=True
        )
        
        body_style = ParagraphStyle(
            'ReportBody',
            parent=styles['BodyText'],
            fontSize=10,
            leading=14,
            textColor=colors.HexColor('#334155'),
            spaceAfter=8
        )
        
        sql_style = ParagraphStyle(
            'SQLCode',
            parent=styles['Code'],
            fontSize=8,
            leading=10,
            textColor=colors.HexColor('#0f766e'),
            backColor=colors.HexColor('#f0fdfa'),
            borderColor=colors.HexColor('#ccfbf1'),
            borderWidth=0.5,
            borderPadding=8,
            spaceAfter=12
        )

        story = []
        
        # Title
        story.append(Paragraph(f"Data Analysis Report: {state['table_name'].replace('data_', '').replace('_', ' ').title()}", title_style))
        story.append(Paragraph(f"Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Prompt: \"{state['user_query']}\"", subtitle_style))
        story.append(Spacer(1, 10))
        
        # SQL Section
        story.append(Paragraph("Executed SQL Query", h2_style))
        story.append(Paragraph(state["generated_sql"].replace("\n", "<br/>"), sql_style))
        
        # Analysis Section
        story.append(Paragraph("Analysis & Findings", h2_style))
        # Convert markdown newlines to HTML break tags for reportlab Paragraph
        analysis_html = state["analysis_result"].replace("\n", "<br/>")
        # Quick cleanups for Markdown bold
        analysis_html = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', analysis_html)
        story.append(Paragraph(analysis_html, body_style))
        story.append(Spacer(1, 10))
        
        # Data Table Section
        story.append(Paragraph("Query Results Data (Top 10 rows)", h2_style))
        results = state["query_results"]
        if results:
            df = pd.DataFrame(results).head(10)
            
            # Format table data
            table_data = [list(df.columns)]
            for _, row in df.iterrows():
                row_vals = []
                for val in row:
                    if isinstance(val, float):
                        row_vals.append(f"{val:,.2f}")
                    else:
                        row_vals.append(str(val))
                table_data.append(row_vals)
                
            # Create Table
            t = Table(table_data, hAlign='LEFT')
            t.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1e3a8a')),
                ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
                ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                ('FONTSIZE', (0,0), (-1,0), 9),
                ('BOTTOMPADDING', (0,0), (-1,0), 6),
                ('TOPPADDING', (0,0), (-1,0), 6),
                ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.HexColor('#f8fafc'), colors.HexColor('#f1f5f9')]),
                ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
                ('FONTSIZE', (0,1), (-1,-1), 8),
                ('BOTTOMPADDING', (0,1), (-1,-1), 4),
                ('TOPPADDING', (0,1), (-1,-1), 4),
            ]))
            story.append(t)
        else:
            story.append(Paragraph("No data retrieved.", body_style))
            
        doc.build(story)
        logger.info(f"Successfully generated PDF report at {pdf_path}")
        return pdf_path

    def generate_html_report(self, state: AgentState, filename_base: str) -> str:
        """Generate a beautiful, interactive glassmorphic HTML report containing the Plotly chart."""
        html_filename = f"{filename_base}.html"
        html_path = os.path.join(self.output_dir, html_filename)
        
        results = state["query_results"] or []
        df = pd.DataFrame(results)
        
        html_template = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Interactive Data Report</title>
    <!-- Tailwind CSS CDN -->
    <script src="https://cdn.tailwindcss.com"></script>
    <!-- Plotly CDN -->
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
    <style>
        body {
            background-color: #0f172a;
            color: #f8fafc;
            font-family: 'Inter', sans-serif;
        }
        .glass-card {
            background: rgba(30, 41, 59, 0.7);
            backdrop-filter: blur(12px);
            border: 1px solid rgba(255, 255, 255, 0.1);
        }
    </style>
</head>
<body class="p-8 max-w-6xl mx-auto">
    <header class="mb-8">
        <h1 class="text-3xl font-extrabold text-transparent bg-clip-text bg-gradient-to-r from-cyan-400 to-indigo-500">
            Interactive Data Analytics Report
        </h1>
        <p class="text-slate-400 text-sm mt-1">
            Generated on {{ generated_time }} | Prompt: "{{ state.user_query }}"
        </p>
    </header>

    <div class="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
        <div class="glass-card p-6 rounded-2xl md:col-span-2">
            <h2 class="text-xl font-bold mb-4 text-cyan-300">Data Visualization</h2>
            <div id="plotly-chart" class="w-full h-[400px]"></div>
        </div>
        <div class="glass-card p-6 rounded-2xl flex flex-col justify-between">
            <div>
                <h2 class="text-xl font-bold mb-4 text-cyan-300">Metadata</h2>
                <div class="space-y-2 text-sm">
                    <p><span class="text-slate-400">Database Table:</span> <code class="bg-slate-800 px-2 py-0.5 rounded text-indigo-300">{{ state.table_name }}</code></p>
                    <p><span class="text-slate-400">Total Rows:</span> {{ row_count }}</p>
                    <p><span class="text-slate-400">Inferred Dialect:</span> SQL</p>
                </div>
            </div>
            <div class="mt-4 pt-4 border-t border-slate-700">
                <a href="./{{ filename_base }}.pdf" download class="block text-center py-2 bg-gradient-to-r from-cyan-500 to-indigo-600 rounded-xl font-medium text-white hover:opacity-90 transition">
                    Download PDF Version
                </a>
            </div>
        </div>
    </div>

    <div class="glass-card p-6 rounded-2xl mb-8">
        <h2 class="text-xl font-bold mb-4 text-cyan-300">SQL Query Executed</h2>
        <pre class="bg-slate-900 p-4 rounded-xl text-emerald-400 font-mono text-sm overflow-x-auto">{{ state.generated_sql }}</pre>
    </div>

    <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div class="glass-card p-6 rounded-2xl">
            <h2 class="text-xl font-bold mb-4 text-cyan-300">Analytical Insights</h2>
            <div class="prose prose-invert max-w-none text-slate-300 text-sm space-y-4">
                {{ analysis_html }}
            </div>
        </div>
        <div class="glass-card p-6 rounded-2xl overflow-x-auto">
            <h2 class="text-xl font-bold mb-4 text-cyan-300">Query Results Sample</h2>
            <table class="w-full text-sm text-left text-slate-300">
                <thead class="text-xs text-slate-400 uppercase bg-slate-800">
                    <tr>
                        {% for col in columns %}
                        <th class="px-4 py-2">{{ col }}</th>
                        {% endfor %}
                    </tr>
                </thead>
                <tbody>
                    {% for row in rows_sample %}
                    <tr class="border-b border-slate-800 hover:bg-slate-800/50">
                        {% for col in columns %}
                        <td class="px-4 py-2">{{ row[col] }}</td>
                        {% endfor %}
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
    </div>

    <script>
        // Render Plotly spec
        const plotlySpec = {{ plotly_spec_json }};
        Plotly.newPlot('plotly-chart', plotlySpec.data, plotlySpec.layout, {responsive: true});
    </script>
</body>
</html>
        """
        
        # Convert markdown styling inside analysis_result to simple HTML paragraphs
        analysis_paragraphs = []
        for p in state["analysis_result"].split('\n\n'):
            if p.strip():
                # bold conversion
                p_html = re.sub(r'\*\*(.*?)\*\*', r'<strong>\1</strong>', p.strip())
                # bullet points conversion
                if p_html.startswith('- ') or p_html.startswith('* '):
                    p_html = f"<ul><li>{p_html[2:]}</li></ul>"
                else:
                    p_html = f"<p>{p_html}</p>"
                analysis_paragraphs.append(p_html)
                
        template = Template(html_template)
        rendered_html = template.render(
            state=state,
            generated_time=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            filename_base=filename_base,
            row_count=len(df),
            columns=df.columns.tolist() if not df.empty else [],
            rows_sample=df.head(15).to_dict(orient='records') if not df.empty else [],
            analysis_html="\n".join(analysis_paragraphs),
            plotly_spec_json=state["plotly_spec"] or '{"data":[], "layout":{}}'
        )
        
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(rendered_html)
            
        logger.info(f"Successfully generated HTML report at {html_path}")
        return html_path

    def generate_reports(self, state: AgentState) -> str:
        """Helper to generate both reports and return the relative path to the PDF."""
        timestamp = int(datetime.now().timestamp())
        filename_base = f"report_{state['table_name']}_{timestamp}"
        
        # Generate both PDF and HTML
        pdf_path = self.generate_pdf_report(state, filename_base)
        self.generate_html_report(state, filename_base)
        
        # Return the relative path of the PDF for state tracking (can be hosted statically)
        relative_path = f"/static/reports/{filename_base}.pdf"
        return relative_path

    def execute_node(self, state: AgentState) -> AgentState:
        """LangGraph node execution function."""
        state["report_path"] = self.generate_reports(state)
        return state
