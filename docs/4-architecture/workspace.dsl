workspace "IT Help Desk" "Internal IT support tickets for one small company" {
    model {
        employee = person "Employee" "Submits and tracks tickets, confirms resolutions"
        engineer = person "Support Engineer" "Takes tickets into work and resolves them"
        helpDesk = softwareSystem "IT Help Desk" "Records IT problems and coordinates their resolution" {
            web = container "Web App" "Presents the service catalog, ticket forms and status" "HTML, JavaScript" "Browser"
            api = container "API" "Enforces ticket rules and manages notification outbox" "Python 3.10+; http.server"
            database = container "Database" "Stores people, services, tickets and pending notifications" "SQLite" "Database"
        }
        mail = softwareSystem "Email Service" "Delivers new ticket notifications to support" "External"
        employee -> web "Submits, tracks, cancels tickets and confirms resolutions with" "HTTPS"
        engineer -> web "Tracks and resolves tickets with" "HTTPS"
        web -> api "Submits tickets, requests lifecycle changes and reads results" "JSON/HTTP"
        api -> database "Reads reference data; stores tickets and notifications atomically" "SQL via sqlite3"
        api -> mail "Delivers queued notifications through" "SMTP"
    }
    views {
        systemContext helpDesk "context" {
            include *
            autolayout tb
        }
        container helpDesk "containers" {
            include *
            autolayout tb
        }
        styles {
            element "Person" {
                shape Person
                background #08427b
                color #ffffff
            }
            element "Software System" {
                background #1168bd
                color #ffffff
            }
            element "External" {
                background #777777
                color #ffffff
            }
            element "Container" {
                background #438dd5
                color #ffffff
            }
            element "Database" {
                shape Cylinder
            }
            element "Browser" {
                shape WebBrowser
            }
            element "Boundary" {
                color #333333
                background #ffffff
                stroke #1168bd
            }
        }
    }
}
