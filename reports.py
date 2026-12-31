from collections import Counter
from io import BytesIO
from datetime import timedelta
from collection_data import details
import pymupdf
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Font, PatternFill

def snapshot(db,today):
    cats=Counter(details(dict(b))['category'] for b in db.execute('SELECT isbn,subject FROM books'))
    total,free=db.execute('SELECT count(*),coalesce(sum(available),0) FROM copies').fetchone()
    members=Counter(r[0] for r in db.execute('SELECT role FROM users'))
    blocked=db.execute('SELECT count(*) FROM access_state WHERE blocked=1').fetchone()[0]
    active,late=db.execute('SELECT count(*),coalesce(sum(CASE WHEN due<? THEN 1 ELSE 0 END),0) FROM loans WHERE returned IS NULL',
                           (today.isoformat(),)).fetchone()
    issues,returns=Counter(),Counter()
    for start,end in db.execute('SELECT issued,returned FROM loans UNION ALL SELECT issued,returned FROM past_loans'):
        issues[start[:7]]+=1
        if end:
            returns[end[:7]]+=1
    monthly=[]
    month=today.replace(day=1)
    for _ in range(6):
        key=month.strftime('%Y-%m')
        monthly.append([key,issues[key],returns[key]])
        month=(month-timedelta(days=1)).replace(day=1)
    return dict(date=today.isoformat(),categories=cats.most_common(),months=monthly[::-1],
        stats={'Titles':sum(cats.values()),'Total copies':total,'Available':free,'Issued copies':total-free,
               'Students':members['student'],'Faculty':members['faculty'],'Blocked':blocked,
               'Pending faculty':db.execute('SELECT count(*) FROM faculty_requests').fetchone()[0],
               'Active loans':active,'Overdue':late,'Unassigned copies':total-free-active,
               'Returns':sum(returns.values())})

def export_excel(data):
    wb=Workbook()
    wb.remove(wb.active)
    for name,headers,rows in [
        ('Overview',['As of '+data['date'],'Count'],list(data['stats'].items())),
        ('Categories',['Category','Titles'],data['categories']),
        ('Circulation',['Month','Issues','Returns'],data['months'])]:
        ws=wb.create_sheet(name)
        ws.append(headers)
        for row in rows:
            ws.append(row)
            ws.cell(ws.max_row,1).data_type='s'
        for c in ws[1]:
            c.fill=PatternFill('solid',fgColor='105844')
            c.font=Font(color='FFFFFF',bold=True)
        ws.freeze_panes='A2'
        for col in 'ABC':
            ws.column_dimensions[col].width=36 if col=='A' else 16
        if rows and name!='Overview':
            chart=BarChart()
            chart.title='Titles by category' if name=='Categories' else 'Monthly circulation'
            chart.add_data(Reference(ws,min_row=1,max_row=ws.max_row,min_col=2,max_col=len(headers)),titles_from_data=True)
            chart.set_categories(Reference(ws,min_col=1,min_row=2,max_row=ws.max_row))
            ws.add_chart(chart,'E2')
    out=BytesIO()
    wb.save(out)
    out.seek(0)
    return out

def export_pdf(data):
    green=(.06,.34,.27)
    doc=pymupdf.open()
    page=doc.new_page(width=595,height=842)
    def write(x,y,t,size=11,bold=False):
        page.insert_text((x,y),str(t),fontsize=size,fontname='hebo' if bold else 'helv',color=green)
    def title():
        write(38,54,'Folio   /   Library report',23,True)
        write(464,53,data['date'])
    title()
    for i,(label,n) in enumerate(data['stats'].items()):
        x,y=38+i%3*175,95+i//3*48
        write(x,y,label)
        write(x,y+20,f'{n:,}',16,True)
    write(38,300,'Circulation over six months',15,True)
    write(38,326,'Month                         Issues               Returns',11,True)
    for i,(month,a,b) in enumerate(data['months']):
        y=346+19*i
        for x,t in [(38,month),(162,a),(246,b)]:
            write(x,y,t)
    write(38,473,'Issued copies include unassigned inventory. Monthly issues count recorded loans only.',10)
    write(38,514,'Titles by category',15,True)
    y=541
    for category,n in data['categories']:
        if y>802:
            page=doc.new_page(width=595,height=842)
            title()
            write(38,94,'Titles by category (continued)',15,True)
            y=125
        write(38,y,category[:32],10)
        page.draw_rect((240,y-9,240+242*n/data['categories'][0][1],y),fill=green,color=None)
        write(500,y,f'{n:,}',10,True)
        y+=22
    return BytesIO(doc.tobytes(deflate=True))
