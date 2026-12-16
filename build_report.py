"""Build a three-page report draft from the loaded SQLite database."""
from pathlib import Path
import sqlite3
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer,
                                PageBreak, Table, TableStyle, Flowable, KeepTogether)

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "database" / "mobility.sqlite3"
OUT = ROOT / "docs" / "technical-report-draft.pdf"
GREEN = colors.HexColor("#28604f")
INK = colors.HexColor("#202c2a")
MUTED = colors.HexColor("#68736e")
PALE = colors.HexColor("#eaf0e9")
ORANGE = colors.HexColor("#d88955")


class BarChart(Flowable):
    def __init__(self, labels, values, title, width=168*mm, height=34*mm, highlight=None):
        super().__init__(); self.labels=labels; self.values=values; self.title=title
        self.width=width; self.height=height; self.highlight=highlight
    def draw(self):
        c=self.canv; w=self.width; h=self.height; c.setFont("Helvetica-Bold",8); c.setFillColor(INK); c.drawString(0,h-8,self.title)
        left=21*mm; bottom=8*mm; chart_h=h-15*mm; chart_w=w-left-2*mm; vmax=max(self.values) or 1
        c.setStrokeColor(colors.HexColor("#dfe4dc")); c.setLineWidth(.4)
        for t in range(1,4):
            y=bottom+chart_h*t/4; c.line(left,y,left+chart_w,y)
        bw=chart_w/len(self.values)*.68; gap=chart_w/len(self.values)
        for i,(label,val) in enumerate(zip(self.labels,self.values)):
            x=left+i*gap+(gap-bw)/2; bh=chart_h*val/vmax
            c.setFillColor(ORANGE if i==self.highlight else GREEN); c.roundRect(x,bottom,bw,bh,1.5,fill=1,stroke=0)
            c.setFillColor(MUTED); c.setFont("Helvetica",5.5)
            if len(self.labels)<=8: c.drawCentredString(x+bw/2,1.8*mm,str(label))
            elif i%3==0 or i==len(self.labels)-1: c.drawCentredString(x+bw/2,1.8*mm,str(label))


class HotspotPlot(Flowable):
    def __init__(self, rows, width=168*mm, height=33*mm):
        super().__init__(); self.rows=rows; self.width=width; self.height=height
    def draw(self):
        c=self.canv; w=self.width; h=self.height; left=24*mm; bottom=7*mm; cw=w-left-2*mm; ch=h-15*mm
        c.setFont("Helvetica-Bold",8); c.setFillColor(INK); c.drawString(0,h-8,"Top pickup grid cells (0.01-degree cells; not taxi zones)")
        c.setStrokeColor(colors.HexColor("#dfe4dc")); c.rect(left,bottom,cw,ch,fill=0,stroke=1)
        if not self.rows: return
        lons=[r[0] for r in self.rows]; lats=[r[1] for r in self.rows]; counts=[r[2] for r in self.rows]
        minx,maxx=min(lons),max(lons); miny,maxy=min(lats),max(lats); vmax=max(counts)
        for lon,lat,n in self.rows:
            x=left+3*mm+(lon-minx)/(maxx-minx or 1)*(cw-6*mm); y=bottom+3*mm+(lat-miny)/(maxy-miny or 1)*(ch-6*mm)
            c.setFillColor(ORANGE); c.setFillAlpha(.4+.6*n/vmax); c.circle(x,y,1.1*mm+1.2*mm*n/vmax,fill=1,stroke=0); c.setFillAlpha(1)
        c.setFillColor(MUTED); c.setFont("Helvetica",6); c.drawString(left,bottom-5*mm,"West  <- longitude ->  East; north is up")


def get_data():
    con=sqlite3.connect(DB)
    summary=con.execute("select trip_count,avg_duration,avg_distance,avg_speed,first_trip,last_trip from dashboard_summary").fetchone()
    hourly=con.execute("select pickup_hour,trip_count,avg_duration from hourly_summary order by pickup_hour").fetchall()
    weekday=con.execute("select pickup_weekday,trip_count,avg_duration from weekday_summary order by pickup_weekday").fetchall()
    hot=con.execute("select longitude,latitude,trip_count from hotspot_summary order by trip_count desc limit 12").fetchall()
    con.close()
    return summary,hourly,weekday,hot


def draw_page(canvas, doc):
    canvas.saveState(); w,h=A4
    canvas.setFillColor(GREEN); canvas.rect(0,h-5*mm,w,5*mm,fill=1,stroke=0)
    canvas.setFont("Helvetica",7); canvas.setFillColor(MUTED)
    canvas.drawString(20*mm,11*mm,"NYC MOBILITY ATLAS  /  TECHNICAL REPORT DRAFT")
    canvas.drawRightString(w-20*mm,11*mm,f"{doc.page}  /  3")
    canvas.restoreState()


def build():
    if not DB.exists(): raise FileNotFoundError("Run loader.py before building the report")
    summary,hourly,weekday,hot=get_data(); n,avgdur,avgdist,avgspeed,start,end=summary
    rejected=1458644-n
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name="TitleX",parent=styles["Title"],fontName="Times-Bold",fontSize=25,leading=28,textColor=INK,spaceAfter=5))
    styles.add(ParagraphStyle(name="Deck",parent=styles["Normal"],fontSize=9.2,leading=13,textColor=MUTED,spaceAfter=10))
    styles.add(ParagraphStyle(name="H2X",parent=styles["Heading2"],fontName="Times-Bold",fontSize=14,leading=16,textColor=GREEN,spaceBefore=5,spaceAfter=4))
    styles.add(ParagraphStyle(name="BodyX",parent=styles["BodyText"],fontSize=8.2,leading=11.2,textColor=INK,spaceAfter=5))
    styles.add(ParagraphStyle(name="SmallX",parent=styles["BodyText"],fontSize=7,leading=9,textColor=MUTED,spaceAfter=3))
    styles.add(ParagraphStyle(name="Callout",parent=styles["BodyText"],fontSize=8,leading=11,textColor=GREEN,leftIndent=7,rightIndent=6,borderColor=GREEN,borderWidth=1,borderPadding=7,spaceBefore=4,spaceAfter=7))
    styles.add(ParagraphStyle(name="CodeX",parent=styles["BodyText"],fontName="Courier",fontSize=6.5,leading=9,textColor=GREEN))
    doc=BaseDocTemplate(str(OUT),pagesize=A4,leftMargin=20*mm,rightMargin=20*mm,topMargin=18*mm,bottomMargin=18*mm,title="NYC Mobility Atlas - Technical Report Draft",author="Project team")
    frame=Frame(doc.leftMargin,doc.bottomMargin,doc.width,doc.height,id="body",leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0)
    doc.addPageTemplates([PageTemplate(id="pages",frames=frame,onPage=draw_page)])
    story=[]
    story += [Paragraph("URBAN MOBILITY DATA EXPLORER",styles["SmallX"]),Paragraph("A city measured in trips",styles["TitleX"]),Paragraph(f"Technical report draft  |  Official Kaggle NYC Taxi Trip Duration training data  |  {n:,} cleaned trips",styles["Deck"])]
    story += [Paragraph("1. Problem framing and dataset",styles["H2X"]),Paragraph(f"The project explores how taxi trip volume, duration, and pickup geography vary across New York City. The source training file contains pickup/drop-off timestamps and coordinates, passenger count, vendor, a store-and-forward flag, and trip duration. It contains no fare, tip, payment, or road-distance fields. The loaded sample spans {start[:10]} through {end[:10]}. The dataset source is the <link href='https://www.kaggle.com/competitions/nyc-taxi-trip-duration/data' color='#28604f'>Kaggle competition data page</link>.",styles["BodyX"])]
    metrics=[["LOADED TRIPS",f"{n:,}"],["AVG DURATION",f"{avgdur/60:.1f} min"],["AVG STRAIGHT-LINE",f"{avgdist:.2f} km"],["AVG EST. SPEED",f"{avgspeed:.1f} km/h"]]
    metric_cells=[Paragraph(f"<b>{label}</b><br/>{value}",styles["SmallX"]) for label,value in metrics]
    tab=Table([metric_cells],colWidths=[doc.width/4]*4)
    tab.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),PALE),("BOX",(0,0),(-1,-1),.5,colors.HexColor("#d9e2d9")),("INNERGRID",(0,0),(-1,-1),.4,colors.white),("FONTNAME",(0,0),(-1,-1),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,-1),8),("TEXTCOLOR",(0,0),(-1,-1),GREEN),("TOPPADDING",(0,0),(-1,-1),8),("BOTTOMPADDING",(0,0),(-1,-1),8)]))
    story += [tab,Spacer(1,5),Paragraph("Cleaning and assumptions",styles["H2X"]),Paragraph(f"The pipeline rejected {rejected} rows: 65 had passenger counts outside 1-6 and 38 had pickup or drop-off coordinates outside a broad NYC sanity envelope. The envelope is a coarse screening boundary, not a city or borough polygon. Timestamp elapsed time was required to agree with the supplied duration within two seconds. The loader retained suspicious records and logged 122 trips with estimated speed over 120 km/h or straight-line distance over 100 km, plus 2,074 trips longer than four hours. These rules are transparent but may retain unusual cases or exclude edge-of-region trips.",styles["BodyX"]),Paragraph("An unexpected value shaped the outlier policy: the maximum recorded duration is 3,526,282 seconds (about 40.8 days). Rather than silently delete long records, the pipeline keeps and flags trips over four hours so the team can inspect them. Distance is Haversine straight-line distance; its related speed is not road distance or actual vehicle speed.",styles["Callout"]),PageBreak()]

    story += [Paragraph("2. System architecture and design",styles["H2X"])]
    arch=Table([["RAW KAGGLE ZIP","PYTHON PIPELINE","SQLITE","FLASK API","BROWSER UI"],["train.csv","clean + derive","trips + rollups","JSON filters","charts + table"]],colWidths=[doc.width/5]*5,rowHeights=[10*mm,9*mm])
    arch.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),GREEN),("TEXTCOLOR",(0,0),(-1,0),colors.white),("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,-1),7),("BACKGROUND",(0,1),(-1,1),PALE),("TEXTCOLOR",(0,1),(-1,1),INK),("ALIGN",(0,0),(-1,-1),"CENTER"),("VALIGN",(0,0),(-1,-1),"MIDDLE"),("BOX",(0,0),(-1,-1),.5,colors.HexColor("#d9e2d9")),("INNERGRID",(0,0),(-1,-1),.4,colors.white)]))
    story += [arch,Spacer(1,6),Paragraph("The app separates the streaming ETL, relational storage, HTTP API, and browser interface. SQLite was selected for reproducible local setup without a database service. The normalized trip table stores one record per unique trip ID, uses typed scalar fields and integrity checks, and indexes pickup time, hour/weekday, duration, and pickup coordinates. Small loader-generated rollups accelerate the unfiltered dashboard; filtered views query trip rows directly. This trades extra local storage and a refresh step for faster default summaries.",styles["BodyX"]),Paragraph("3. Derived fields and manual algorithm",styles["H2X"]),Paragraph("Pickup hour and weekday come from the pickup timestamp. Straight-line distance uses Haversine; estimated speed equals distance divided by trip duration. A custom binary min-heap ranks pickup grid cells by trip count. It stores only the current top k candidates: insert until full, then replace the root when a better candidate arrives and sift down. For g cells, time is O(g log k) and extra space is O(k).",styles["BodyX"])]
    code=Paragraph("for each (cell, count):<br/>  if heap size &lt; k: insert; sift up<br/>  else if candidate outranks root: replace root; sift down<br/>return the k retained cells in descending count order",styles["CodeX"])
    pseudo=Table([["PSEUDOCODE: BOUNDED TOP-K HEAP"],[code]],colWidths=[doc.width])
    pseudo.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),PALE),("TEXTCOLOR",(0,0),(-1,-1),GREEN),("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),("FONTNAME",(0,1),(-1,1),"Courier"),("FONTSIZE",(0,0),(-1,-1),7),("LEADING",(0,1),(-1,1),10),("BOX",(0,0),(-1,-1),.5,colors.HexColor("#d9e2d9")),("LEFTPADDING",(0,0),(-1,-1),8),("RIGHTPADDING",(0,0),(-1,-1),8),("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6)]))
    story += [pseudo,Spacer(1,5),Paragraph("Hand-check this implementation with team-selected counts, for example A=8, B=3, C=11, D=6, E=9 and k=3. Expected top cells: C, E, A. Add a brief explanation in your own words of how heap replacement and ordering work.",styles["SmallX"]),PageBreak()]

    story += [Paragraph("4. Insights and interpretation",styles["H2X"]),Paragraph("These results are descriptive summaries of the cleaned training sample, not evidence of causes.",styles["Deck"])]
    story += [BarChart([str(x[0]) for x in hourly],[x[1] for x in hourly],"Pickup volume by hour (18:00 is highlighted)",highlight=18),Paragraph(f"Pickup volume peaks at 18:00 with {hourly[18][1]:,} trips and reaches its minimum at 05:00 with {hourly[5][1]:,} trips (about {hourly[18][1]/hourly[5][1]:.1f} times as many at the peak). This shows a pronounced daily rhythm in the records; it does not explain why it occurs.",styles["SmallX"]),Spacer(1,3)]
    days=["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]
    story += [BarChart(days,[x[1] for x in weekday],"Pickup volume by weekday (Friday is highlighted)",highlight=4),Paragraph(f"Friday records the most trips ({weekday[4][1]:,}); Monday records {weekday[0][1]:,}, about 19.3% fewer. Mean duration is {weekday[4][2]/60:.2f} minutes Friday and {weekday[0][2]/60:.2f} minutes Monday. Trip counts and duration alone cannot attribute the difference to commuting, events, weather, or service supply.",styles["SmallX"])]
    story += [Spacer(1,10),HotspotPlot(hot),Paragraph(f"The top 0.01-degree pickup grid cell is centered near {hot[0][1]:.3f} N, {abs(hot[0][0]):.3f} W and contains {hot[0][2]:,} trips (about {hot[0][2]/n*100:.1f}% of loaded records). The leading cells cluster around Manhattan. Grid cells are approximate spatial bins, not official taxi zones; coordinate clipping and bin size shape this pattern.",styles["SmallX"]),Spacer(1,3),Paragraph("5. Reflection and future work",styles["H2X"]),Paragraph("TEAM COMPLETION REQUIRED: Add one real technical challenge, how the team resolved it, individual coding contributions, and a next step based on your own experience. Do not submit this prompt unchanged. Attach the completed course participation sheet and add the recorded walkthrough link to README.md.",styles["Callout"])]
    OUT.parent.mkdir(parents=True,exist_ok=True); doc.build(story); print(OUT)


if __name__ == "__main__": build()

