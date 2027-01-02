workspace "Sizes" "Boxes, text and labels whose styles give them a size" {

    !identifiers hierarchical

    model {
        customer = person "Customer" "Orders online and collects in store." "Small text"

        shop = softwareSystem "Online Shop" "Sells to customers." {
            web = container "Storefront" "Shows the catalogue and takes orders." "React" "Wide"
            api = container "Order API" "Checks, prices and stores orders." "Python" "Large text"
            worker = container "Fulfilment worker" "Sends paid orders to the warehouse." "Python" "Tall"
            orders = container "Orders" "Every order and its state." "PostgreSQL" "Datastore"
            cache = container "Prices" "Today's prices." "Redis"
        }

        customer -> shop.web "Orders with" "HTTPS"
        shop.web -> shop.api "Sends the basket and the customer's chosen store to" "JSON over HTTPS" "Large label"
        shop.api -> shop.orders "Writes each order, with its lines and its price, to" "SQL" "Wide label"
        shop.api -> shop.cache "Looks up today's price of every line in" "RESP" "Narrow label"
        shop.worker -> shop.orders "Takes paid orders from" "SQL"
    }

    views {
        container shop "sizes" "Each box and label beside ones of the usual size" {
            include *
            autoLayout tb
        }

        styles {
            # Structurizr's own defaults: the same as saying nothing.
            element "Element" {
                width 450
                fontSize 24
                color #ffffff
            }
            element "Person" {
                shape Person
            }
            element "Small text" {
                fontSize 22
            }
            element "Wide" {
                width 700
                shape WebBrowser
            }
            element "Large text" {
                fontSize 36
            }
            element "Tall" {
                height 500
            }
            element "Datastore" {
                shape Cylinder
                width 600
                height 400
            }
            relationship "Large label" {
                fontSize 36
            }
            relationship "Wide label" {
                width 400
            }
            relationship "Narrow label" {
                width 100
            }
        }
    }
}
