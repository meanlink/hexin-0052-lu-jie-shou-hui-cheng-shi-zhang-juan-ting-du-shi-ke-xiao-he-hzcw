def stops(marks, dwells):
    """Add three milliseconds of guided movement for each millimeter between marks."""
    clock=0
    previous=0
    result=[]
    for mark,dwell in zip(marks,dwells,strict=True):
        clock+=(mark["position_mm"]-previous)*3
        result.append((mark,clock,dwell))
        clock+=dwell
        previous=mark["position_mm"]
    return result,clock
