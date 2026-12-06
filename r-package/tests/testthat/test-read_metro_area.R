context("read_metro_area")

# skip tests because they take too much time
skip_if(Sys.getenv("TEST_ONE") != "")
testthat::skip_on_cran()

# Reading the data -----------------------

testthat::test_that("read_metro_area", {

  # read data and check sf object
  testthat::expect_true(is(read_metro_area(year=1970), "sf"))
  test_sf <- read_metro_area(year=2024)
  testthat::expect_true(is(test_sf, "sf"))

  # filter state code
  test_sf <- read_metro_area(year=2024, code_state = 33)
  testthat::expect_true(is(test_sf, "sf"))
  testthat::expect_true(33 %in% unique(test_sf$code_state))

  test_sf <- read_metro_area(year=2024, code_state = c(33, 35))
  testthat::expect_true(is(test_sf, "sf"))
  testthat::expect_true(all(c(33, 35) %in% unique(test_sf$code_state)))

  # filter state abbrev
  test_sf <- read_metro_area(year=2024, code_state = 'RJ')
  testthat::expect_true(is(test_sf, "sf"))
  testthat::expect_true('RJ' %in% unique(test_sf$abbrev_state))

  test_sf <- read_metro_area(year=2024, code_state = c('RJ', 'SP'))
  testthat::expect_true(is(test_sf, "sf"))
  testthat::expect_true(all(c('RJ', 'SP') %in% unique(test_sf$abbrev_state)))

  # duplicate municipality alert (#456)
  sp_msgs <- testthat::capture_messages(
    read_metro_area(year = 2024, code_state = "SP", showProgress = FALSE)
  )
  testthat::expect_match(paste(sp_msgs, collapse = " "), "more than once")
  testthat::expect_silent(
    read_metro_area(year = 2024, code_state = "SP", showProgress = FALSE, verbose = FALSE)
  )

})


testthat::test_that("alert_duplicate_metro_munis reports duplicates accurately", {

  # Unique municipalities emit no message
  unique_df <- data.frame(
    code_muni = c(3304557, 3303302),
    name_metro = c("RM Rio de Janeiro", "RM Rio de Janeiro"),
    subdivision = c("Sub A", "Sub B"),
    stringsAsFactors = FALSE
  )
  testthat::expect_silent(geobr:::alert_duplicate_metro_munis(unique_df))

  # Same-metro multiple subdivisions (Sao Paulo x5)
  subdiv_df <- data.frame(
    code_muni = rep(3550308, 5),
    name_metro = rep("Recorte Metropolitano de S\u00e3o Paulo", 5),
    subdivision = paste("Sub-regi\u00e3o", 1:5),
    stringsAsFactors = FALSE
  )
  testthat::expect_message(
    geobr:::alert_duplicate_metro_munis(subdiv_df),
    "1 municipality appears more than once.*multiple subdivisions"
  )

  # Same-metro repeats without subdivision column (e.g. 2003 schema)
  no_subdiv_df <- data.frame(
    code_muni = c(3302007, 3302007),
    name_metro = c("Rm Rio de Janeiro", "Rm Rio de Janeiro"),
    stringsAsFactors = FALSE
  )
  msgs <- testthat::capture_messages(geobr:::alert_duplicate_metro_munis(no_subdiv_df))
  testthat::expect_match(paste(msgs, collapse = " "), "within the same metropolitan area")
  testthat::expect_false(grepl("subdivisions", paste(msgs, collapse = " ")))

  # Multi-metro overlaps across different metropolitan areas
  multi_metro_df <- data.frame(
    code_muni = c(4201307, 4201307, 4202057, 4202057),
    name_metro = c("RM A", "RM B", "RM A", "RM B"),
    subdivision = rep("N\u00facleo", 4),
    stringsAsFactors = FALSE
  )
  testthat::expect_message(
    geobr:::alert_duplicate_metro_munis(multi_metro_df),
    "2 municipalities appear more than once.*across multiple metropolitan areas"
  )

  # Combined same-metro and multi-metro duplicates
  combined_df <- data.frame(
    code_muni = c(3550308, 3550308, 4201307, 4201307),
    name_metro = c("RM SP", "RM SP", "RM A", "RM B"),
    subdivision = c("Sub 1", "Sub 2", "Sub X", "Sub X"),
    stringsAsFactors = FALSE
  )
  testthat::expect_message(
    geobr:::alert_duplicate_metro_munis(combined_df),
    "1 within the same metropolitan area.*1 across multiple metropolitan areas"
  )

  # NA code_muni values are ignored without false positives
  na_df <- data.frame(
    code_muni = c(NA_real_, NA_real_, 3304557),
    name_metro = c("RM A", "RM A", "RM A"),
    stringsAsFactors = FALSE
  )
  testthat::expect_silent(geobr:::alert_duplicate_metro_munis(na_df))

})



# ERRORS and messagens  -----------------------
testthat::test_that("read_metro_area", {

  # Wrong year
  testthat::expect_error(read_metro_area())
  testthat::expect_error(read_metro_area(year=9999999))
  testthat::expect_error(read_metro_area(year="xxx"))

  # filter state
  testthat::expect_error(read_metro_area(code_state = c('RJ', 33)))
  testthat::expect_error(read_metro_area(code_state = 'banana'))
  testthat::expect_error(read_metro_area(code_state = 999999999))

})
