workspace "Icon positions" "An icon over, under and beside the text of every kind of box" {

    !identifiers hierarchical

    model {
        reader = person "Reader" "Looks things up." "Left"
        editor = person "Editor" "Writes the articles." "Bottom"

        site = softwareSystem "News Site" "Publishes articles." {
            usual = container "Archive" "Keeps every article." "PostgreSQL" "Store"
            under = container "Library" "Keeps every picture." "PostgreSQL" "Store,Bottom"
            beside = container "Index" "Finds articles by any word in them, in the order readers want." "OpenSearch" "Store,Left"
            page = container "Front page" "Shows the latest articles." "React" "Page,Left"
            hub = container "Dispatcher" "Routes each event." "Go" "Hub,Left"
            tinted = container "Mailer" "Sends the newsletter." "Python" "Glyph,Left"
            short = container "Clock" "Starts the nightly import." "cron" "Short,Left"
            big = container "Importer" "Reads agency feeds." "Python" "Big,Bottom"
            round = container "Queue" "Holds events in order." "Kafka" "Round,Left"
            event = container "Published" "An article is out." "Event" "Event,Left"
        }

        reader -> site.page "Reads"
        editor -> site.page "Writes on"
        site.page -> site.beside "Searches"
        site.page -> site.usual "Reads from"
        site.page -> site.under "Shows pictures from"
        site.beside -> site.hub "Listens to"
        site.usual -> site.hub "Sends changes to"
        site.hub -> site.tinted "Starts"
        site.hub -> site.round "Fills"
        site.big -> site.hub "Sends articles to"
        site.short -> site.big "Starts"
        site.round -> site.event "Ends in"
    }

    views {
        container site "positions" "Each box says where its icon is" {
            include *
            autoLayout lr
        }

        styles {
            element "Element" {
                color #ffffff
                background #1168bd
                icon "../icons-and-groups/icons/basic/Server_48.svg"
            }
            element "Person" {
                shape Person
                background #08427b
            }
            element "Store" {
                shape Cylinder
                icon "../icons-and-groups/icons/basic/Database_48.svg"
            }
            element "Page" {
                shape WebBrowser
            }
            element "Hub" {
                shape Hexagon
            }
            element "Glyph" {
                icon "../icons-and-groups/icons/outline/Cloud.svg"
            }
            element "Short" {
                metadata false
                description false
            }
            element "Big" {
                fontSize 32
                height 500
            }
            element "Round" {
                shape Circle
                width 150
                height 150
                metadata false
                description false
            }
            element "Event" {
                shape Circle
                width 44
                height 44
                metadata false
                description false
                properties {
                    "c4studio.label.position" "below"
                }
            }
            element "Bottom" {
                iconPosition Bottom
            }
            element "Left" {
                iconPosition Left
            }
        }
    }
}
