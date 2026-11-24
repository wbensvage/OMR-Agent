"""Conservative candidate components. Grouping never certifies identity or training use."""
import hashlib
def build_components(ids,groups):
    ids=list(ids)
    if len(ids)!=len(set(ids)):raise ValueError("Duplicate IDs")
    parent={i:i for i in ids}
    def find(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]];i=parent[i]
        return i
    for group in groups:
        group=list(group)
        if any(i not in parent for i in group):raise ValueError("Unknown group member")
        if not group:continue
        first=find(group[0])
        for i in group[1:]:
            other=find(i)
            if first!=other:
                lo,hi=sorted((first,other));parent[hi]=lo;first=lo
    components={}
    for i in ids:components.setdefault(find(i),[]).append(i)
    result=[]
    for members in components.values():
        members.sort()
        cid=hashlib.sha256("\n".join(members).encode()).hexdigest()
        result.append(dict(component_id=cid,members=members))
    return sorted(result,key=lambda r:r["component_id"])
def reasons_for_component(members,reason_sets):
    return {name:sorted(set(members)&set(ids)) for name,ids in reason_sets.items() if set(members)&set(ids)}
