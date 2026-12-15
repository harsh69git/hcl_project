// =============================================================================
// Project 21: IPL Player Performance Dashboard — Power Query M Connection Script
// Supports switching between Processed CSVs and Oracle Database Star Schema
// =============================================================================

let
    // Parameter 1: Set DataSourceMode to "CSV" or "Oracle"
    DataSourceMode = "CSV",
    CsvFolderPath = "C:\Users\Harsh\OneDrive\Desktop\hcl project\data\processed\",
    OracleServer = "localhost:1521/XEPDB1",
    OracleSchema = "IPL_USER",

    LoadTable = (TableName as text) as table =>
        if DataSourceMode = "Oracle" then
            let
                Source = Oracle.Database(OracleServer, [HierarchicalNavigation=true]),
                SchemaNav = Source{[Schema=OracleSchema]}[Data],
                TableNav = SchemaNav{[Name=Text.Upper(TableName)]}[Data]
            in
                TableNav
        else
            let
                CsvSource = Csv.Document(
                    File.Contents(CsvFolderPath & TableName & ".csv"),
                    [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]
                ),
                Promoted = Table.PromoteHeaders(CsvSource, [PromoteAllScalars=true])
            in
                Promoted
in
    [
        dim_season         = LoadTable("dim_season"),
        dim_venue          = LoadTable("dim_venue"),
        dim_team           = LoadTable("dim_team"),
        dim_player         = LoadTable("dim_player"),
        dim_match          = LoadTable("dim_match"),
        fact_deliveries    = LoadTable("fact_deliveries"),
        fact_match_batting = LoadTable("fact_match_batting"),
        fact_match_bowling = LoadTable("fact_match_bowling")
    ]
