import csv
import io
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from pathlib import Path

try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False

try:
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors
    from reportlab.lib.units import inch
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False


class ExportManager:
    """Manager untuk export data ke berbagai format"""
    
    def __init__(self, database):
        """Initialize export manager"""
        self.db = database
    
    def export_violations_csv(self, violations: List[Dict], filename: str = None) -> str:
        """Export violations ke CSV"""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"apd_violations_{timestamp}.csv"
        
        # Prepare CSV data
        csv_data = []
        for violation in violations:
            csv_data.append({
                'Timestamp': datetime.fromtimestamp(violation['timestamp']).strftime('%Y-%m-%d %H:%M:%S'),
                'Person ID': violation['person_id'],
                'Violation Type': violation['violation_type'],
                'Confidence': f"{violation['confidence']:.2f}",
                'Bbox X1': violation.get('bbox_x1', ''),
                'Bbox Y1': violation.get('bbox_y1', ''),
                'Bbox X2': violation.get('bbox_x2', ''),
                'Bbox Y2': violation.get('bbox_y2', ''),
                'Image Path': violation.get('image_path', '')
            })
        
        # Write CSV
        output = io.StringIO()
        if csv_data:
            writer = csv.DictWriter(output, fieldnames=csv_data[0].keys())
            writer.writeheader()
            writer.writerows(csv_data)
        
        return output.getvalue()
    
    def export_violations_excel(self, violations: List[Dict], filename: str = None) -> bytes:
        """Export violations ke Excel"""
        if not OPENPYXL_AVAILABLE:
            raise ImportError("openpyxl is required for Excel export")
        
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"apd_violations_{timestamp}.xlsx"
        
        # Create workbook
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Violations"
        
        # Headers
        headers = [
            'Timestamp', 'Person ID', 'Violation Type', 'Confidence',
            'Bbox X1', 'Bbox Y1', 'Bbox X2', 'Bbox Y2', 'Image Path'
        ]
        
        # Style headers
        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
        header_alignment = Alignment(horizontal="center", vertical="center")
        
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
        
        # Data rows
        for row, violation in enumerate(violations, 2):
            ws.cell(row=row, column=1, value=datetime.fromtimestamp(violation['timestamp']).strftime('%Y-%m-%d %H:%M:%S'))
            ws.cell(row=row, column=2, value=violation['person_id'])
            ws.cell(row=row, column=3, value=violation['violation_type'])
            ws.cell(row=row, column=4, value=f"{violation['confidence']:.2f}")
            ws.cell(row=row, column=5, value=violation.get('bbox_x1', ''))
            ws.cell(row=row, column=6, value=violation.get('bbox_y1', ''))
            ws.cell(row=row, column=7, value=violation.get('bbox_x2', ''))
            ws.cell(row=row, column=8, value=violation.get('bbox_y2', ''))
            ws.cell(row=row, column=9, value=violation.get('image_path', ''))
        
        # Auto-adjust column widths
        for col in range(1, len(headers) + 1):
            column_letter = get_column_letter(col)
            max_length = 0
            for row in range(1, len(violations) + 2):
                cell_value = ws[f"{column_letter}{row}"].value
                if cell_value:
                    max_length = max(max_length, len(str(cell_value)))
            ws.column_dimensions[column_letter].width = min(max_length + 2, 50)
        
        # Save to bytes
        output = io.BytesIO()
        wb.save(output)
        output.seek(0)
        return output.getvalue()
    
    def export_violations_pdf(self, violations: List[Dict], filename: str = None) -> bytes:
        """Export violations ke PDF"""
        if not REPORTLAB_AVAILABLE:
            raise ImportError("reportlab is required for PDF export")
        
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"apd_violations_{timestamp}.pdf"
        
        # Create PDF
        output = io.BytesIO()
        doc = SimpleDocTemplate(output, pagesize=A4, rightMargin=72, leftMargin=72, topMargin=72, bottomMargin=18)
        
        # Styles
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=16,
            spaceAfter=30,
            alignment=1  # Center
        )
        
        # Content
        story = []
        
        # Title
        story.append(Paragraph("Laporan Pelanggaran APD", title_style))
        story.append(Spacer(1, 12))
        
        # Summary
        total_violations = len(violations)
        helmet_violations = len([v for v in violations if 'Helm' in v['violation_type']])
        vest_violations = len([v for v in violations if 'Rompi' in v['violation_type']])
        strap_violations = len([v for v in violations if 'Tali' in v['violation_type']])
        
        summary_text = f"""
        <b>Ringkasan Laporan</b><br/>
        Tanggal: {datetime.now().strftime('%d %B %Y %H:%M:%S')}<br/>
        Total Pelanggaran: {total_violations}<br/>
        Tidak Pakai Helm: {helmet_violations}<br/>
        Tidak Pakai Rompi: {vest_violations}<br/>
        Tali Helm Tidak Terpasang: {strap_violations}
        """
        story.append(Paragraph(summary_text, styles['Normal']))
        story.append(Spacer(1, 20))
        
        # Table data
        table_data = [['Waktu', 'Person ID', 'Jenis Pelanggaran', 'Confidence']]
        
        for violation in violations:
            timestamp = datetime.fromtimestamp(violation['timestamp']).strftime('%d/%m/%Y %H:%M:%S')
            table_data.append([
                timestamp,
                violation['person_id'],
                violation['violation_type'],
                f"{violation['confidence']:.2f}"
            ])
        
        # Create table
        table = Table(table_data)
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        
        story.append(table)
        
        # Build PDF
        doc.build(story)
        output.seek(0)
        return output.getvalue()
    
    def export_statistics_report(self, days: int = 30) -> Dict[str, Any]:
        """Export comprehensive statistics report"""
        stats = self.db.get_violation_stats(days=days)
        
        # Get additional data
        logs = self.db.get_system_logs(limit=50)
        db_info = self.db.get_database_info()
        
        report = {
            'generated_at': datetime.now().isoformat(),
            'period_days': days,
            'violation_stats': stats,
            'recent_logs': logs[:10],  # Last 10 logs
            'database_info': db_info,
            'summary': {
                'total_violations': stats['total_violations'],
                'most_common_violation': self._get_most_common_violation(stats),
                'violation_trend': self._calculate_violation_trend(stats['daily_breakdown']),
                'compliance_rate': self._calculate_compliance_rate(stats)
            }
        }
        
        return report
    
    def _get_most_common_violation(self, stats: Dict) -> str:
        """Get most common violation type"""
        violation_counts = {
            'Helm': stats.get('helmet_violations', 0),
            'Rompi': stats.get('vest_violations', 0),
            'Tali Helm': stats.get('strap_violations', 0)
        }
        return max(violation_counts, key=violation_counts.get)
    
    def _calculate_violation_trend(self, daily_breakdown: List[Dict]) -> str:
        """Calculate violation trend (increasing/decreasing/stable)"""
        if len(daily_breakdown) < 2:
            return "Tidak cukup data"
        
        recent_days = daily_breakdown[:7]  # Last 7 days
        if len(recent_days) < 2:
            return "Tidak cukup data"
        
        recent_avg = sum(day['daily_violations'] for day in recent_days) / len(recent_days)
        older_avg = sum(day['daily_violations'] for day in recent_days[3:]) / max(1, len(recent_days[3:]))
        
        if recent_avg > older_avg * 1.1:
            return "Meningkat"
        elif recent_avg < older_avg * 0.9:
            return "Menurun"
        else:
            return "Stabil"
    
    def _calculate_compliance_rate(self, stats: Dict) -> float:
        """Calculate compliance rate (simplified)"""
        total_violations = stats.get('total_violations', 0)
        if total_violations == 0:
            return 100.0
        
        # This is a simplified calculation
        # In real implementation, you'd need total detections vs violations
        estimated_detections = total_violations * 10  # Assume 10:1 ratio
        compliance_rate = max(0, (estimated_detections - total_violations) / estimated_detections * 100)
        return round(compliance_rate, 1)
    
    def export_daily_summary(self, date: str = None) -> Dict[str, Any]:
        """Export daily summary for specific date"""
        if not date:
            date = datetime.now().strftime('%Y-%m-%d')
        
        # Get violations for specific date
        violations = self.db.get_violations(
            start_date=date,
            end_date=date,
            limit=1000
        )
        
        # Get daily stats
        daily_stats = self.db.get_violation_stats(days=1)
        
        summary = {
            'date': date,
            'total_violations': len(violations),
            'violations_by_type': {
                'helmet': len([v for v in violations if 'Helm' in v['violation_type']]),
                'vest': len([v for v in violations if 'Rompi' in v['violation_type']]),
                'strap': len([v for v in violations if 'Tali' in v['violation_type']])
            },
            'violations_by_hour': self._group_violations_by_hour(violations),
            'top_violators': self._get_top_violators(violations),
            'violations': violations
        }
        
        return summary
    
    def _group_violations_by_hour(self, violations: List[Dict]) -> Dict[int, int]:
        """Group violations by hour of day"""
        hourly_counts = {}
        for violation in violations:
            hour = datetime.fromtimestamp(violation['timestamp']).hour
            hourly_counts[hour] = hourly_counts.get(hour, 0) + 1
        return hourly_counts
    
    def _get_top_violators(self, violations: List[Dict], limit: int = 5) -> List[Dict]:
        """Get top violators by count"""
        violator_counts = {}
        for violation in violations:
            person_id = violation['person_id']
            if person_id not in violator_counts:
                violator_counts[person_id] = 0
            violator_counts[person_id] += 1
        
        # Sort by count and return top violators
        sorted_violators = sorted(violator_counts.items(), key=lambda x: x[1], reverse=True)
        return [{'person_id': person_id, 'count': count} for person_id, count in sorted_violators[:limit]]
