from src.build_flask import app, GET, render_template, POST, request
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from main import LagerSystem
from src.constants.presets import units, categoryPrefixes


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
        print('test')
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

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///lager.sqlite"
app.run(host='0.0.0.0',port=5000,debug=True)