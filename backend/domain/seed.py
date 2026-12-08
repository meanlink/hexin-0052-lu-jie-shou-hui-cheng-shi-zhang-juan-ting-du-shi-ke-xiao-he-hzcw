def seed(conn):
    conn.execute(
        "INSERT INTO display_scrolls(code,scene,length_mm) VALUES ('SC-04','白桦站房手绘长卷',1200) ON CONFLICT DO NOTHING"
    )
    for name,pos,count,needed in (("GATE",40,1,True),("CLOCK",335,2,False),("CART",770,3,False),("TAIL",1165,2,True)):
        conn.execute(
            "INSERT INTO stopping_marks(scroll_code,mark,position_mm,caption_count,mandatory) "
            "VALUES ('SC-04',%s,%s,%s,%s) ON CONFLICT DO NOTHING",(name,pos,count,needed)
        )
    for cohort in range(4):
        for index,pos in enumerate((40,180,335,540,770,940,1165)):
            count=(cohort+index)%4
            ms=5200+count*980+round((pos-430)**2/520)+cohort*55
            conn.execute(
                "INSERT INTO guide_practice(sample_code,scroll_code,rehearsal_code,position_mm,caption_count,dwell_ms) "
                "VALUES (%s,'SC-04',%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                (f"P-{cohort}-{index}",f"CO-{cohort}",pos,count,ms),
            )
