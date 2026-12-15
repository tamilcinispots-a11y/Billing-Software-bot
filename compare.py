
def compare_lists(old_rows,new_rows):
 old={(r["product_name"].casefold(),r["size"].casefold()):r for r in old_rows};new={(r["product_name"].casefold(),r["size"].casefold()):r for r in new_rows}
 out={k:[] for k in ("increased","decreased","added","missing","unchanged")}
 for key,n in new.items():
  if key not in old:out["added"].append({"product_name":n["product_name"],"size":n["size"],"new_price":n.get("bill_price")})
  else:
   o=old[key];a=o.get("bill_price");b=n.get("bill_price");item={"product_name":n["product_name"],"size":n["size"],"old_price":a,"new_price":b,"change":round(b-a,2) if a is not None and b is not None else None}
   out["unchanged" if a==b else "increased" if a is not None and b is not None and b>a else "decreased"].append(item)
 for key,o in old.items():
  if key not in new:out["missing"].append({"product_name":o["product_name"],"size":o["size"],"old_price":o.get("bill_price")})
 out["summary"]="Rate comparison: "+", ".join(f"{k.title()} {len(out[k])}" for k in ("increased","decreased","added","missing","unchanged"))
 return out
