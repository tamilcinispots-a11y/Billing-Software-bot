def calculate_prices(bill_price,purchase_discount,retail_increase):
 if bill_price is None or purchase_discount is None or retail_increase is None:raise ValueError("Bill Price and both discount percentages are required")
 cost=round(float(bill_price)*(1-float(purchase_discount)/100),2)
 sale=round(cost*(1+float(retail_increase)/100),2)
 return {"cost_price":cost,"sale_price":sale}
