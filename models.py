from pydantic import BaseModel
from datetime import datetime
from typing import List, Dict, Optional, Any


#################################################################
# PRODUCT

class Product(BaseModel):
	id:               Optional[int]  = None
	name:             str
	category:         str
	store:            str
	location:         str
	price:            float
	unit:             str   = "each"
	typical_quantity: float = 1.0
	priority:         int   = 4       #1=essential, 2=important, 3=general, 4=optional
	frequency_score:  float = 0.0
	model_config = {"from_attributes": True}

class ProductCreate(BaseModel):
	name:             str
	category:         str
	store:            str
	location:         str
	price:            float
	unit:             str   = "each"
	typical_quantity: float = 1.0
	priority:         int   = 4


#################################################################
# SHOPPING

class ShoppingListQuery(BaseModel):
	location:       str
	min_budget:     float
	max_budget:     float
	target_budget:  Optional[float]       = None
	categories:     Optional[List[str]]   = None
	store:          Optional[str]         = None
	exclude:        Optional[List[str]]   = None
	preferences:    Optional[List[Dict]]  = None  #eg [{"type": "keyword", "value": "organic"}]
	priority_focus: Optional[int]         = None  #only include products at or above this priority

class ShoppingListItem(BaseModel):
	product_id:      Optional[int] = None
	name:            str
	category:        str
	price:           float
	store:           str
	quantity:        int   = 1
	unit:            str   = "each"
	priority:        int
	frequency_score: float = 0.0
	selected_reason: Optional[str] = None

class ShoppingListResponse(BaseModel):
	items:                  List[ShoppingListItem]
	total_cost:             float
	min_budget:             float
	max_budget:             float
	location:               str
	categories_covered:     List[str]
	budget_efficiency:      float = 0.0
	preference_match_score: float = 0.0
	created_at:             datetime = None
