import re
import scrapy
from manual_scraper_ext.items import Manual


class SignaturehardwareSpider(scrapy.Spider):
    name = "signaturehardware.com"

    start_urls = ["https://www.signaturehardware.com/"]
    custom_settings = {
        "DOWNLOAD_DELAY": 0.5,
        "CONCURRENT_REQUESTS": 5,
        "ZYTE_SMARTPROXY_ENABLED": True,
    }
    models_list = ["Carraway", "Bradenton", "Elongated", "Pendleton", "Kerrick", "Sitka", "Jastrow", "Mission", "Ambrus", "Finbarr", "Traeger", "Wicker", "Piran", "Milnor", "Kalska" ,"Hallgrin", "Cousteau", "Griggs", "Aurick", "Tolland", "Satcher", "Marconi", "Angelou", "Greyfield", "Edgehill", "Caribana", "Calverton", "Amberley", "Southgate", "Ravenel", "Delacour", "Brinstead", "Alledonia", "Sitka", "Sarasota", "Carpini", "Harrington", "Fahlman", "Kardon", "Colborne", "Curie", "Duffy", "Ulric", "Amyr", "Beasley", "Carmen", "Destin", "Lattimore", "Tosca", "Cooper", "Calhoun", "Hollyn", "Lentz", "Myers", "Cierra", "Jessamy", "Rainsville", "Cromwell", "Claudia", "Finnian", "Lexia", "Vassor", "Sheba", "Winifred", "Boyce", "Leith", "Freestanding", "Odenwald", "Honeycomb", "Orvin", "Sidra", "Rodino", "Ardell", "Osian", "Lars", "Chauvet", "Minette", "Jarek", "Stacia", "Hyder"]

    def parse(self, response, **kwargs):
        li_elements = response.css(".nav.navbar-nav li")

        for li in li_elements:
            parent_url = li.css("a::attr(href)").get()
            product_parent = li.css("a::text").get()
            if product_parent:
                product_parent = product_parent.strip()
                if product_parent.startswith("Shop All "):
                    product_parent = product_parent.replace("Shop All ", "", 1)
            cb_kwargs = {}
            cb_kwargs["product_parent"] = product_parent
            if product_parent and parent_url and '/shop-all-' in parent_url and '/shop-all-sale' not in parent_url:
                yield scrapy.Request(
                    parent_url,
                    callback=self.parse_category,
                    cb_kwargs=cb_kwargs,
                )

    def parse_category(self, response, **cb_kwargs):
        result_count = response.css("div#updated-filter-second-row::attr(data-result-count)").get()

        if result_count:
            result_count = int(result_count)
            page_size = 100  # Constant page size
            # Calculate number of pages needed
            num_pages = (result_count + page_size - 1) // page_size

            for page in range(num_pages):
                start_index = page * page_size
                url = f"{response.url}?sz={page_size}&startIndex={start_index}"

                yield scrapy.Request(
                    url=url,
                    callback=self.parse_products,
                    cb_kwargs=cb_kwargs,
                )

    def parse_products(self, response, **cb_kwargs):
        products = response.css(".row.grid-and-footer-container div.col-6.col-sm-4.grid-tile")

        for product in products:
            product_url = product.css(
                "div.product.rfk-product-tile div.product-tile div.image-container a.tile-image-container::attr(href)").get()
            if product_url:
                product_url = response.urljoin(product_url)
                cb_kwargs["url"] = product_url
                yield scrapy.Request(
                    product_url,
                    callback=self.parse_item,
                    cb_kwargs=cb_kwargs,
                )
            else:
                self.logger.info("Product url not found")

    def parse_item(self, response, **cb_kwargs):
        is_item_set = response.css(".product-detail.set-item")
        if len(is_item_set)>0:
            self.logger.warning(f"Product is set of items so skipping is URL:'{response.url}'")
            return

        collection_name = response.css("ul.from-collection-list li a::text").get()
        if collection_name:
            collection_name = collection_name.replace("Collection", "").strip()

        thumb_url = response.css(".c-product-detail__img-wrapper img::attr(src)").get()

        sku = response.css("span.product-sku::text").get()
        if sku == "null":
            sku = None

        if not sku:
            sku = response.css("span.associate-product-sku::text").get()
            if sku == "null":
                sku = None
                self.logger.info(f"Associate SKU also not found URL:{response.url}")
            elif sku:
                self.logger.info(f"SKU not found in primary location, using 'associate-product-sku' as SKU URL:{response.url}")

        product_title = response.css("h1.product-name.hidden-md-down::text").get()

        if product_title:
            product_title = product_title.strip()

        next_word = None
        if collection_name and product_title and collection_name in product_title:
            words = product_title.split()
            collection_words = collection_name.split()
            try:
                collection_index = words.index(collection_words[0])
                next_index = collection_index + len(collection_words)
                if next_index < len(words):
                    next_word = words[next_index]
            except ValueError:
                self.logger.warning(f"Collection name '{collection_name}' not found in product title words URL:{response.url}")

        list = response.css("ol.breadcrumb li")
        product = None
        if list:
            li = list[-1]
            product = li.css("a::text").get()
            if product:
                product = re.sub(r'collections?', '', product, flags=re.IGNORECASE)
                product = product.strip()

        backup_Model = None
        if product_title and product:
            split_product = product.split(" ")
            split_product_title = product_title.split(" - ")
            found = False
            for word in split_product:
                if found:
                    break
                for sentence in split_product_title:
                    word_match = word in sentence
                    if not word_match and word.endswith('s'):
                        word_without_s = word[:-1]
                        word_match = word_without_s in sentence
                    if word_match:
                        backup_Model = sentence
                        found = True
                        break
            if not found:
                backup_Model = split_product_title[0]

        model = None
        if collection_name and next_word:
            model = collection_name + " " + next_word
        else:
            if backup_Model:
                self.logger.warning(f"collection_name or next_word are null so set the backup_Model as model URL:{response.url}")
                model = backup_Model
            elif product_title:
                self.logger.warning(f"Backup model not found, set the product_title as model URL:{response.url}")
                model = product_title

        if model:
            for m in self.models_list:
                if m.lower() in model.lower():
                    model = m
                    break

        if sku:
            model = model + " " + sku

        file_url = None
        resource_links = response.css(".resource-container a.resource-link")
        for link in resource_links:
            link_text = link.css("span.attribute-value::text").get()
            if link_text and link_text.strip() == "Installation Instructions":
                file_url = link.css("::attr(href)").get()
                break

        if sku and model and file_url and thumb_url and product:
            manual = Manual()
            manual["url"] = cb_kwargs.get("url")
            manual["brand"] = "Signature Hardware"
            manual["model"] = sku
            manual["model_2"] = model
            manual["product_lang"] = "en"
            manual["file_urls"] = [file_url]
            manual["thumb_urls"] = thumb_url
            manual["product"] = product
            manual["product_parent"] = cb_kwargs.get("product_parent")
            manual["type"] = "Installation Instructions"
            manual["source"] = "signaturehardware.com"
            yield manual
        else:
            self.logger.warning(f"model:{sku} or model_2:{model} or file_url:{file_url} or thumb_url:{thumb_url} or product:{product} 'May be Null' URL:{response.url}")
