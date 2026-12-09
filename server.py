from src.build_flask import app, GET, render_template, POST, request
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from main import LagerSystem
from src.constants.presets import units, categoryPrefixes, storage_location_types, storage_location_title_svgs


class ServerSide:
    @app.route('/',methods = [GET])
    def index():

        lager = LagerSystem("lager.db")
        
        template = render_template('main.html',
                            show_item_amount = lager.get_collection_amount(),
                            storage_location_amount = lager.get_storage_location_amount(),
                            bookings_today = 69,
                            minimum_stock_level_amount =lager.get_minimum_stock_level_amount(),
                            activitys = lager.get_history(),
                            minimum_stock_levels = lager.get_minimum_stock_levels()
                            )
        
        lager.quit()
        return template

    @app.route('/create/item',methods = [GET, POST])
    def create_item():
        lager = LagerSystem("lager.db")

        if request.method.upper() == POST:
            print(request.form)
            
            data = request.form
            lager.create_article(
                sku=data['itemSku'],
                name=data['itemName'],
                einheit=data['itemUnit'],
                mindestbestand=int(data['itemMinStock']),
                barcode = data['itemBarcode'],
                kategorie = data['itemCategory'],
                preis = float(data['itemPrice']),
                hersteller = data['itemManufacturer']
            )
        
        
        template = render_template('create_item.html',
                            units = units,
                            category_prefixes = categoryPrefixes
                            )
        
        lager.quit()
        return template

    @app.route('/create/storage_location',methods = [GET, POST])
    def create_storage_location():
        lager = LagerSystem("lager.db")

        if request.method.upper() == POST:
            print(request.form)
            data = request.form
            lager.create_storage_location(
                code = data['binCodeInput'],
                beschreibung=data['notesInput'],
                ucontainer=data['uConSelect'],
                type = data['binType'],
                gesperrt = '' if data['statusSelect'] == 'active' else data['statusSelect']
            )
            
        template = render_template('create_storage_location.html',
                                   storage_location_types= storage_location_types,
                                   storage_locations = lager.get_storage_locations())
        lager.quit()
        return template
    
    @app.route('/read/collection',methods = [GET])
    def read_collection():
        lager = LagerSystem("lager.db")
            
        template = render_template('read_collection.html',
                                   collection = lager.get_stock(),
                                   types = storage_location_title_svgs,
                                   min_stock = lager.get_minimum_stock_level_amount(),
                                   out_of_stock = lager.get_out_of_stock_amount(),
                                   collection_size = lager.get_collection_amount())
        lager.quit()
        return template
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///lager.sqlite"
app.run(host='0.0.0.0',port=5000,debug=True)