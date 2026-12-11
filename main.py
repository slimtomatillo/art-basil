import argparse
import sys
import time
import datetime as dt
import logging
import pandas as pd
import numpy as np
import os
from config import configure_logging, DB_FILES
import descriptions
import image_audit
import images
import processing
from processing import update_event_phases
from manual_check import check_manual_events
from scraper_health import find_stale_venues, find_unseen_events, find_description_gaps, report as report_scraper_health
import utils
from utils import load_db
from scrapers.sf import de_young, sfmoma, cjm, bampfa, sf_women_artists, asian_art_museum, omca, \
    kala, cantor, museum_of_craft_and_design, sj_museum_of_art, madrone_art_bar, walt_disney_family_museum, \
    moad, ica_san_jose, minnesota_street_project, berkeley_art_center, southern_exposure, svma, \
    richmond_art_center, anderson_collection, wattis_institute, triton_museum, palo_alto_art_center, \
    art_works_downtown, sanchez_art_center, marinmoca, marin_society_of_artists, \
    mercury_20_gallery, creative_growth, transmission_gallery, the_grand_gallery_oakland, slate_contemporary, \
    manna_gallery, helvella_art, thelma_harris_art_gallery, hashimoto_contemporary, jenkins_johnson_gallery, \
    jessica_silverman_gallery, fraenkel_gallery, traywick_contemporary, acci_gallery, abrams_claghorn_gallery, \
    headlands_center_for_the_arts, shooting_gallery, el_cerrito_city_hall_gallery, civic_center_art_gallery, \
    oakland_photo_workshop, gearbox_gallery, fm_oakland, johansson_projects, gray_loft_gallery, \
    dictee_art_exhibition, di_rosa, macla, mills_college_art_museum, sfac_galleries, root_division, \
    chinese_culture_center, chandler_gallery, gray_area, bartolini_gallery, sfo_museum, somarts, \
    catharine_clark_gallery
from scrapers.la import lacma, the_broad, getty, norton_simon, hammer, moca, huntington, \
    skirball_cultural_center, usc_fisher_museum_of_art, fowler_museum_at_ucla, vincent_price_art_museum, armory_center_for_the_arts, japanese_american_national_museum, eighteenth_street_arts_center, usc_pacific_asia_museum, wende_museum, craft_contemporary, \
    california_african_american_museum, molaa, ica_la, \
    regen_projects, david_kordansky_gallery, night_gallery, roberts_projects, nazarian_curcio, francois_ghebaly, charlie_james_gallery, anat_ebgi_gallery, commonwealth_and_council, gagosian_beverly_hills, spruth_magers_los_angeles, kohn_gallery, jeffrey_deitch, academy_museum, autry_museum, long_beach_museum_of_art, dataland, lucas_museum
from scrapers.mtl import mbam, mccord_stewart, phi_foundation, belgo_galleries, oboro, skol, circa, blouin_division, \
    galerie_uqam, arsenal_art_contemporain, ellen_art_gallery, cca, galerie_simon_blais, \
    fonderie_darling, art_mur, la_guilde
from scrapers.tor import moca_toronto, power_plant, aga_khan, ago, gardiner_museum, \
    textile_museum_of_canada, bata_shoe_museum, koffler_arts, mercer_union, gallery_tpw, gallery_44, \
    interaccess, paul_petro_contemporary_art, nicholas_metivier_gallery, olga_korper_gallery, cooper_cole, \
    doris_mccarthy_gallery, onsite_gallery, stephen_bulger_gallery, goldfarb_gallery, propeller_art_gallery, \
    art_museum_uoft, image_centre, daniel_faria_gallery, royal_ontario_museum, trinity_square_video, xpace, a_space_gallery
from scrapers.nyc import whitney, guggenheim, studio_museum_in_harlem, frick_collection, david_zwirner, pace_gallery, night_gallery_new_york
from scrapers.nyc import cooper_hewitt, jewish_museum, museum_of_the_city_of_new_york, neue_galerie_new_york, noguchi_museum, drawing_center, \
    museum_of_arts_and_design, international_center_of_photography, bronx_museum_of_the_arts, american_folk_art_museum
from scrapers.nyc import pioneer_works, bric, white_columns, smack_mellon, the_kitchen, center_for_book_arts
from scrapers.nyc import leslie_lohman_museum, grey_art_museum, socrates_sculpture_park
from scrapers.nyc import galleries as nyc_galleries
from scrapers.pdx import (adams_and_ollman, chefas_projects, galleries as pdx_galleries, lewis_clark_hoffman_gallery, nationale, pearl_galleries,
                          oregon_contemporary, psu_littman_white, reed_cooley_gallery)
from scrapers.nyc import metropolitan_museum_of_art, museum_of_modern_art, brooklyn_museum, gagosian, hauser_and_wirth
from scrapers.nyc import asia_society_museum, el_museo_del_barrio, museum_of_the_moving_image, queens_museum
from scrapers.nyc import new_museum, gladstone_gallery, moma_ps1
from scrapers.nyc import jack_shainman_gallery, museum_of_chinese_in_america, sikkema_malloy_jenkins
from scrapers.nyc import dia_art_foundation
from scrapers.ist import istanbul_modern, sakip_sabanci, salt, pera_museum, arter, galerist, pi_artworks, zilberman_gallery, depo_istanbul, elgiz_museum, anna_laudel, rahmi_koc_museum, borusan_contemporary, art_on_istanbul

# Scrapers whose sites are fetched through the paid ZenRows proxy (see
# utils.PROXY_DOMAINS), mapped to the venue names they write data under (some
# write several). A refresh of these costs about 375 credits (255 for the current and
# upcoming pages, 120 for the past-exhibition pages) and the free allowance is 5,000 a
# month, so they are refreshed every 4 days, and their past pages every other time. The costliest venues
# whose shows change slowly (utils.PROXY_SLOW_VENUES) are refreshed every 8 days.
PROXIED_VENUES = {
    "BAMPFA": ["BAMPFA"],
    "Cantor Arts Center": ["Cantor Arts Center"],
    "de Young Museum": ["de Young", "Legion of Honor"],
    "Southern Exposure": ["Southern Exposure"],
    "Asian Art Museum": ["Asian Art Museum"],
    "Norton Simon Museum": ["Norton Simon Museum"],
    "Huntington": ["Huntington"],
    "AGO": ["AGO"],
    "Art Museum at the University of Toronto": ["Art Museum at the University of Toronto"],
    "Armory Center for the Arts": ["Armory Center for the Arts"],
    "Marin Civic Center": ["Marin Civic Center"],
    "Galerie Simon Blais": ["Galerie Simon Blais"],
    "Mills College Art Museum": ["Mills College Art Museum"],
    "Creative Growth Art Center": ["Creative Growth Art Center"],
    "SFAC Galleries": ["SFAC Galleries"],
    "Root Division": ["Root Division"],
    "Chinese Culture Center of San Francisco": ["Chinese Culture Center of San Francisco"],
    # New York, tier 4 (WEBSITE-121): about 76 credits a month each, 152 for Gagosian (two pages)
    "The Metropolitan Museum of Art": ["The Metropolitan Museum of Art"],
    "Museum of Modern Art": ["Museum of Modern Art"],
    "Brooklyn Museum": ["Brooklyn Museum"],
    "Gagosian": ["Gagosian"],
    # Los Angeles: reads the same two gagosian.com pages (50 credits) for its Beverly Hills shows. It was missing
    # from this list, so it was fetched every day (about 1,500 credits a month); now every 8 days (utils.PROXY_SLOW_VENUES)
    "Gagosian Beverly Hills": ["Gagosian Beverly Hills"],
    "Hauser & Wirth": ["Hauser & Wirth"],
    "Asia Society Museum": ["Asia Society Museum"],
    "El Museo del Barrio": ["El Museo del Barrio"],
    "Museum of the Moving Image": ["Museum of the Moving Image"],
    "Dia Chelsea": ["Dia Chelsea"],
    # David Zwirner (WEBSITE-131): one page, 10 credits, every 8 days (utils.PROXY_SLOW_VENUES)
    "David Zwirner": ["David Zwirner"],
    # Blocked since early December 2026; every 8 days (utils.PROXY_SLOW_VENUES)
    "Oakland Museum of California": ["Oakland Museum of California"],
    "Royal Ontario Museum": ["Royal Ontario Museum"],
    "The Drawing Center": ["The Drawing Center"],
}
# "Every 4 days" with 12 hours of slack, so run-to-run start-time jitter can't push a
# venue to every 5th day. A venue is due once its newest event is this old; a failed
# fetch leaves it that old, so it is retried on the next daily run.
PROXY_REFRESH_MIN_AGE = dt.timedelta(days=utils.PROXY_REFRESH_DAYS) - dt.timedelta(hours=12)

def proxy_min_age(venue):
    """The age at which a proxied venue is due: its refresh interval (utils.proxy_refresh_days) less 12 hours."""
    return dt.timedelta(days=utils.proxy_refresh_days(venue)) - dt.timedelta(hours=12)

def proxy_refresh_due(region, venue, now=None):
    """True if a proxied scraper's data is old enough (or absent) to refresh."""
    now = now or dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    db = load_db(DB_FILES[region])
    stamps = [dt.datetime.strptime(e['last_updated'][:19], "%Y-%m-%d %H:%M:%S")
              for data_venue in PROXIED_VENUES[venue]
              for e in db.get(data_venue, {}).values() if e.get('last_updated')]
    return not stamps or now - max(stamps) >= proxy_min_age(venue)

# Proxied venues whose scrapers read the same pages, as (region, venue) pairs. When one of a group is due, all of it
# runs in that run, so the members stay on the same days and the later ones read the pages from utils.PROXY_PAGE_CACHE
# at no cost. Gagosian: both scrapers read gagosian.com's Current and Upcoming pages (50 credits) and keep their own city.
PROXY_SHARED_FETCH = [
    frozenset({('nyc', 'Gagosian'), ('la', 'Gagosian Beverly Hills')}),
]

def proxy_due_this_run(region, venue, decided):
    """proxy_refresh_due, but a venue in a PROXY_SHARED_FETCH group is due when any of its group is. The group's answer is
    worked out once and kept in `decided` (one dict per run), because the first member to run makes its own data fresh."""
    for group in PROXY_SHARED_FETCH:
        if (region, venue) in group:
            if group not in decided:
                decided[group] = any(proxy_refresh_due(r, v) for r, v in sorted(group))
            return decided[group]
    return proxy_refresh_due(region, venue)

def get_venue_scrapers(selected_regions=None, selected_venues=None, skip_venues=None):
    """Return dictionary of venue:scraper pairs and venue-to-region mapping"""
    all_scrapers = {
        'sf': {
            "de Young Museum": de_young.scrape_de_young_and_legion_of_honor,
            "SFMOMA": sfmoma.scrape_sfmoma,
            "Contemporary Jewish Museum": cjm.scrape_contemporary_jewish_museum,
            "BAMPFA": bampfa.scrape_bampfa_exhibitions,
            "SF Women Artists": sf_women_artists.scrape_sfwomenartists,
            "Asian Art Museum": [
                asian_art_museum.scrape_asian_art_museum_current_events,
                asian_art_museum.scrape_asian_art_museum_past_events,
            ],
            "Oakland Museum of California": omca.scrape_oak_museum_of_ca_exhibitions,
            "Kala Art Institute": kala.scrape_kala_exhibitions,
            "Cantor Arts Center": cantor.scrape_cantor_exhibitions,
            "Museum of Craft and Design": museum_of_craft_and_design.scrape_museum_of_craft_and_design_exhibitions,
            "San Jose Museum of Art": sj_museum_of_art.scrape_sj_museum_of_art_exhibitions,
            "Madrone Art Bar": madrone_art_bar.scrape_madrone_art_bar,
            "The Walt Disney Family Museum": walt_disney_family_museum.scrape_walt_disney_family_museum,
            "Museum of the African Diaspora": moad.scrape_moad_exhibitions,
            "Institute of Contemporary Art San Jose": ica_san_jose.scrape_ica_san_jose,
            "Minnesota Street Project": minnesota_street_project.scrape_minnesota_street_project,
            "Berkeley Art Center": berkeley_art_center.scrape_berkeley_art_center,
            "Southern Exposure": southern_exposure.scrape_southern_exposure,
            "Sonoma Valley Museum of Art": svma.scrape_svma,
            "Richmond Art Center": richmond_art_center.scrape_richmond_art_center,
            "Anderson Collection": anderson_collection.scrape_anderson_collection,
            "Wattis Institute": wattis_institute.scrape_wattis_institute,
            "Triton Museum of Art": triton_museum.scrape_triton_museum,
            "Palo Alto Art Center": palo_alto_art_center.scrape_palo_alto_art_center,
            "Art Works Downtown": art_works_downtown.scrape_art_works_downtown,
            "Sanchez Art Center": sanchez_art_center.scrape_sanchez_art_center,
            "Marin Museum of Contemporary Art": marinmoca.scrape_marinmoca,
            "Marin Society of Artists": marin_society_of_artists.scrape_marin_society_of_artists,
            "di Rosa": di_rosa.scrape_di_rosa,
            "MACLA": macla.scrape_macla,
            "SFAC Galleries": sfac_galleries.scrape_sfac_galleries,
            "Root Division": root_division.scrape_root_division,
            "Gray Area": gray_area.scrape_gray_area,
            "SFO Museum": sfo_museum.scrape_sfo_museum,
            "SOMArts": somarts.scrape_somarts,
            "Catharine Clark Gallery": catharine_clark_gallery.scrape_catharine_clark_gallery,
            "Chinese Culture Center of San Francisco": chinese_culture_center.scrape_chinese_culture_center,
            "Mills College Art Museum": mills_college_art_museum.scrape_mills_college_art_museum,
            "Marin Civic Center": civic_center_art_gallery.scrape_civic_center_art_gallery,
            "Bartolini Gallery": bartolini_gallery.scrape_bartolini_gallery,
            "Oakland Photo Workshop": oakland_photo_workshop.scrape_oakland_photo_workshop,
            "GearBox Gallery": gearbox_gallery.scrape_gearbox_gallery,
            "FM Oakland": fm_oakland.scrape_fm_oakland,
            "Johansson Projects": johansson_projects.scrape_johansson_projects,
            "Gray Loft Gallery": gray_loft_gallery.scrape_gray_loft_gallery,
            "Dictée Art & Exhibition": dictee_art_exhibition.scrape_dictee_art_exhibition,
            "Mercury 20 Gallery": mercury_20_gallery.scrape_mercury_20_gallery,
            "Creative Growth Art Center": creative_growth.scrape_creative_growth,
            "Transmission Gallery": transmission_gallery.scrape_transmission_gallery,
            "The Grand Gallery Oakland": the_grand_gallery_oakland.scrape_the_grand_gallery_oakland,
            "SLATE Contemporary": slate_contemporary.scrape_slate_contemporary,
            "Manna Gallery": manna_gallery.scrape_manna_gallery,
            "Helvella Art": helvella_art.scrape_helvella_art,
            "Thelma Harris Art Gallery": thelma_harris_art_gallery.scrape_thelma_harris_art_gallery,
            "Hashimoto Contemporary": hashimoto_contemporary.scrape_hashimoto_contemporary,
            "Chandler Gallery": chandler_gallery.scrape_chandler_gallery,
            "Jenkins Johnson Gallery": jenkins_johnson_gallery.scrape_jenkins_johnson_gallery,
            "Jessica Silverman Gallery": jessica_silverman_gallery.scrape_jessica_silverman_gallery,
            "Fraenkel Gallery": fraenkel_gallery.scrape_fraenkel_gallery,
            "Traywick Contemporary": traywick_contemporary.scrape_traywick_contemporary,
            "ACCI Gallery": acci_gallery.scrape_acci_gallery,
            "Abrams Claghorn Gallery": abrams_claghorn_gallery.scrape_abrams_claghorn_gallery,
            "Headlands Center for the Arts": headlands_center_for_the_arts.scrape_headlands_center_for_the_arts,
            "Shooting Gallery": shooting_gallery.scrape_shooting_gallery,
            "El Cerrito City Hall Gallery": el_cerrito_city_hall_gallery.scrape_el_cerrito_city_hall_gallery,
        },
        'la': {
            "LACMA": lacma.scrape_lacma_exhibitions,
            "The Broad": the_broad.scrape_the_broad_exhibitions,
            "Getty": getty.scrape_getty_exhibitions,
            "Norton Simon Museum": norton_simon.scrape_norton_simon_exhibitions,
            "Hammer Museum": hammer.scrape_hammer_exhibitions,
            "MOCA": moca.scrape_moca_exhibitions,
            "Huntington": huntington.scrape_huntington,
            "Skirball Cultural Center": skirball_cultural_center.scrape_skirball_cultural_center,
            "USC Fisher Museum of Art": usc_fisher_museum_of_art.scrape_usc_fisher_museum_of_art,
            "Fowler Museum at UCLA": fowler_museum_at_ucla.scrape_fowler_museum_at_ucla,
            "Vincent Price Art Museum": vincent_price_art_museum.scrape_vincent_price_art_museum,
            "Armory Center for the Arts": armory_center_for_the_arts.scrape_armory_center_for_the_arts,
            "Japanese American National Museum": japanese_american_national_museum.scrape_japanese_american_national_museum,
            "18th Street Arts Center": eighteenth_street_arts_center.scrape_eighteenth_street_arts_center,
            "USC Pacific Asia Museum": usc_pacific_asia_museum.scrape_usc_pacific_asia_museum,
            "Wende Museum": wende_museum.scrape_wende_museum,
            "Academy Museum of Motion Pictures": academy_museum.scrape_academy_museum,
            "Autry Museum of the American West": autry_museum.scrape_autry_museum,
            "Long Beach Museum of Art": long_beach_museum_of_art.scrape_long_beach_museum_of_art,
            "Dataland": dataland.scrape_dataland,
            "Lucas Museum of Narrative Art": lucas_museum.scrape_lucas_museum,
            "Craft Contemporary": craft_contemporary.scrape_craft_contemporary,
            "California African American Museum": california_african_american_museum.scrape_california_african_american_museum,
            "Museum of Latin American Art": molaa.scrape_molaa,
            "Institute of Contemporary Art, Los Angeles": ica_la.scrape_ica_la,
            "Regen Projects": regen_projects.scrape_regen_projects,
            "David Kordansky Gallery": david_kordansky_gallery.scrape_david_kordansky_gallery,
            "Night Gallery": night_gallery.scrape_night_gallery,
            "Roberts Projects": roberts_projects.scrape_roberts_projects,
            "Nazarian / Curcio": nazarian_curcio.scrape_nazarian_curcio,
            "François Ghebaly": francois_ghebaly.scrape_francois_ghebaly,
            "Charlie James Gallery": charlie_james_gallery.scrape_charlie_james_gallery,
            "Anat Ebgi Gallery": anat_ebgi_gallery.scrape_anat_ebgi_gallery,
            "Commonwealth and Council": commonwealth_and_council.scrape_commonwealth_and_council,
            "Gagosian Beverly Hills": gagosian_beverly_hills.scrape_gagosian_beverly_hills,
            "Sprüth Magers Los Angeles": spruth_magers_los_angeles.scrape_spruth_magers_los_angeles,
            "Kohn Gallery": kohn_gallery.scrape_kohn_gallery,
            "Jeffrey Deitch Los Angeles": jeffrey_deitch.scrape_jeffrey_deitch,
        },
        'mtl': {
            "Montreal Museum of Fine Arts": mbam.scrape_mbam_exhibitions,
            "McCord Stewart Museum": mccord_stewart.scrape_mccord_stewart_exhibitions,
            "PHI Foundation": phi_foundation.scrape_phi_foundation_exhibitions,
            "Belgo Building galleries": belgo_galleries.scrape_belgo_galleries,
            "OBORO": oboro.scrape_oboro,
            "SKOL": skol.scrape_skol,
            "CIRCA art actuel": circa.scrape_circa,
            "Blouin Division": blouin_division.scrape_blouin_division,
            "Galerie de l'UQAM": galerie_uqam.scrape_galerie_uqam,
            "Arsenal art contemporain": arsenal_art_contemporain.scrape_arsenal_art_contemporain,
            "Leonard & Bina Ellen Art Gallery": ellen_art_gallery.scrape_ellen_art_gallery,
            "Canadian Centre for Architecture": cca.scrape_cca,
            "Galerie Simon Blais": galerie_simon_blais.scrape_galerie_simon_blais,
            "Fonderie Darling": fonderie_darling.scrape_fonderie_darling,
            "Art Mûr": art_mur.scrape_art_mur,
            "La Guilde": la_guilde.scrape_la_guilde,
        },
        'tor': {
            "MOCA Toronto": moca_toronto.scrape_moca_toronto_exhibitions,
            "The Power Plant": power_plant.scrape_power_plant_exhibitions,
            "Aga Khan Museum": aga_khan.scrape_aga_khan_exhibitions,
            "AGO": ago.scrape_ago,
            "Gardiner Museum": gardiner_museum.scrape_gardiner_museum,
            "Textile Museum of Canada": textile_museum_of_canada.scrape_textile_museum_of_canada,
            "Bata Shoe Museum": bata_shoe_museum.scrape_bata_shoe_museum,
            "Koffler Arts": koffler_arts.scrape_koffler_arts,
            "Mercer Union": mercer_union.scrape_mercer_union,
            "Gallery TPW": gallery_tpw.scrape_gallery_tpw,
            "Gallery 44": gallery_44.scrape_gallery_44,
            "InterAccess": interaccess.scrape_interaccess,
            "Paul Petro Contemporary Art": paul_petro_contemporary_art.scrape_paul_petro_contemporary_art,
            "Nicholas Metivier Gallery": nicholas_metivier_gallery.scrape_nicholas_metivier_gallery,
            "Olga Korper Gallery": olga_korper_gallery.scrape_olga_korper_gallery,
            "Cooper Cole": cooper_cole.scrape_cooper_cole,
            "Daniel Faria Gallery": daniel_faria_gallery.scrape_daniel_faria_gallery,
            "Doris McCarthy Gallery": doris_mccarthy_gallery.scrape_doris_mccarthy_gallery,
            "Onsite Gallery": onsite_gallery.scrape_onsite_gallery,
            "Stephen Bulger Gallery": stephen_bulger_gallery.scrape_stephen_bulger_gallery,
            "The Joan and Martin Goldfarb Gallery of York University": goldfarb_gallery.scrape_goldfarb_gallery,
            "Propeller Art Gallery": propeller_art_gallery.scrape_propeller_art_gallery,
            "Art Museum at the University of Toronto": art_museum_uoft.scrape_art_museum_uoft,
            "The Image Centre": image_centre.scrape_image_centre,
            "Royal Ontario Museum": royal_ontario_museum.scrape_royal_ontario_museum,
            "Trinity Square Video": trinity_square_video.scrape_trinity_square_video,
            "XPACE Cultural Centre": xpace.scrape_xpace,
            "A Space Gallery": a_space_gallery.scrape_a_space_gallery,
        },
        'nyc': {
            "Whitney Museum of American Art": whitney.scrape_whitney,
            "Guggenheim Museum": guggenheim.scrape_guggenheim,
            "The Studio Museum in Harlem": studio_museum_in_harlem.scrape_studio_museum_in_harlem,
            "The Frick Collection": frick_collection.scrape_frick_collection,
            "David Zwirner": david_zwirner.scrape_david_zwirner,
            "Pace Gallery": pace_gallery.scrape_pace_gallery,
            "Night Gallery New York": night_gallery_new_york.scrape_night_gallery_new_york,
            "Cooper Hewitt": cooper_hewitt.scrape_cooper_hewitt,
            "The Jewish Museum": jewish_museum.scrape_jewish_museum,
            "Museum of the City of New York": museum_of_the_city_of_new_york.scrape_museum_of_the_city_of_new_york,
            "Neue Galerie New York": neue_galerie_new_york.scrape_neue_galerie_new_york,
            "The Noguchi Museum": noguchi_museum.scrape_noguchi_museum,
            "The Drawing Center": drawing_center.scrape_drawing_center,
            "Museum of Arts and Design": museum_of_arts_and_design.scrape_museum_of_arts_and_design,
            "International Center of Photography": international_center_of_photography.scrape_international_center_of_photography,
            "The Bronx Museum of the Arts": bronx_museum_of_the_arts.scrape_bronx_museum_of_the_arts,
            "American Folk Art Museum": american_folk_art_museum.scrape_american_folk_art_museum,
            "Pioneer Works": pioneer_works.scrape_pioneer_works,
            "BRIC": bric.scrape_bric,
            "White Columns": white_columns.scrape_white_columns,
            "Leslie-Lohman Museum of Art": leslie_lohman_museum.scrape_leslie_lohman_museum,
            "Grey Art Museum": grey_art_museum.scrape_grey_art_museum,
            "Socrates Sculpture Park": socrates_sculpture_park.scrape_socrates_sculpture_park,
            "Smack Mellon": smack_mellon.scrape_smack_mellon,
            "The Kitchen": the_kitchen.scrape_the_kitchen,
            "Center for Book Arts": center_for_book_arts.scrape_center_for_book_arts,
            "The Metropolitan Museum of Art": metropolitan_museum_of_art.scrape_metropolitan_museum_of_art,
            "Museum of Modern Art": museum_of_modern_art.scrape_museum_of_modern_art,
            "Brooklyn Museum": brooklyn_museum.scrape_brooklyn_museum,
            "Gagosian": gagosian.scrape_gagosian,
            "Hauser & Wirth": hauser_and_wirth.scrape_hauser_and_wirth,
            "Asia Society Museum": asia_society_museum.scrape_asia_society_museum,
            "El Museo del Barrio": el_museo_del_barrio.scrape_el_museo_del_barrio,
            "Museum of the Moving Image": museum_of_the_moving_image.scrape_museum_of_the_moving_image,
            "New Museum": new_museum.scrape_new_museum,
            "Gladstone Gallery": gladstone_gallery.scrape_gladstone_gallery,
            "MoMA PS1": moma_ps1.scrape_moma_ps1,
            "Jack Shainman Gallery": jack_shainman_gallery.scrape_jack_shainman_gallery,
            "Museum of Chinese in America": museum_of_chinese_in_america.scrape_museum_of_chinese_in_america,
            "Sikkema Malloy Jenkins": sikkema_malloy_jenkins.scrape_sikkema_malloy_jenkins,
            "Dia Chelsea": dia_art_foundation.scrape_dia_art_foundation,
            "Queens Museum": queens_museum.scrape_queens_museum,
            **nyc_galleries.scrapers(),
        },
        'pdx': {
            **pdx_galleries.scrapers(),
            "Oregon Contemporary": oregon_contemporary.scrape_oregon_contemporary,
            "Carnation Contemporary": oregon_contemporary.scrape_carnation_contemporary,
            "Cooley Gallery": reed_cooley_gallery.scrape_cooley_gallery,
            "Adams and Ollman": adams_and_ollman.scrape_adams_and_ollman,
            "Littman and White Galleries": psu_littman_white.scrape_psu_littman_white,
            "Hoffman Gallery": lewis_clark_hoffman_gallery.scrape_hoffman_gallery,
            "Nationale": nationale.scrape_nationale,
            "Waterstone Gallery": pearl_galleries.scrape_waterstone_gallery,
            "Laura Vincent Gallery": pearl_galleries.scrape_laura_vincent_gallery,
            "Gallery 114": pearl_galleries.scrape_gallery_114,
            "Chefas Projects": chefas_projects.scrape_chefas_projects,
        },
        'ist': {
            "Istanbul Modern": istanbul_modern.scrape_istanbul_modern_exhibitions,
            "Sakıp Sabancı Museum": sakip_sabanci.scrape_sakip_sabanci_exhibitions,
            "SALT": salt.scrape_salt_exhibitions,
            "Pera Museum": pera_museum.scrape_pera_museum_exhibitions,
            "Arter": arter.scrape_arter_exhibitions,
            "Galerist": galerist.scrape_galerist,
            "Pi Artworks Istanbul": pi_artworks.scrape_pi_artworks,
            "Zilberman Istanbul": zilberman_gallery.scrape_zilberman_gallery,
            "DEPO": depo_istanbul.scrape_depo_istanbul,
            "Elgiz Museum of Contemporary Art": elgiz_museum.scrape_elgiz_museum,
            "Anna Laudel Istanbul": anna_laudel.scrape_anna_laudel,
            "Rahmi M. Koç Museum": rahmi_koc_museum.scrape_rahmi_koc_museum,
            "Borusan Contemporary": borusan_contemporary.scrape_borusan_contemporary,
            "Art On Istanbul": art_on_istanbul.scrape_art_on_istanbul,
        }
    }
    
    # Create venue to region mapping
    venue_to_region = {}
    for region, scrapers in all_scrapers.items():
        for venue in scrapers:
            venue_to_region[venue] = region
    
    # Filter and flatten scrapers as before
    if selected_regions:
        all_scrapers = {k: v for k, v in all_scrapers.items() if k in selected_regions}
    
    venues = {}
    for region_scrapers in all_scrapers.values():
        venues.update(region_scrapers)
    
    if selected_venues:
        venues = {k: v for k, v in venues.items() if k in selected_venues}
    
    if skip_venues:
        venues = {k: v for k, v in venues.items() if k not in skip_venues}
    
    return venues, venue_to_region

def main(env='prod', selected_regions=None, selected_venues=None, skip_venues=None, write_summary=True):
    configure_logging(env)
    logging.info("----------NEW LOG----------")
    logging.info(f"Environment: {env}")

    start_time = time.time()
    logging.info('Starting the scraping process')

    # Log selection criteria if specified
    if selected_regions:
        logging.info(f"Selected regions: {selected_regions}")
    if selected_venues:
        logging.info(f"Selected venues: {selected_venues}")
    if skip_venues:
        logging.info(f"Skipping venues: {skip_venues}")

    # Get both the scrapers and the mapping
    venues, venue_to_region = get_venue_scrapers(selected_regions, selected_venues, skip_venues)

    # A scraper that raises must not stop the others (or the commit step that
    # follows) - a site redesign in one venue would otherwise lose the whole day's
    # data for every region. Crashes are collected and reported below.
    failed = []
    utils.PROXY_PAGE_CACHE = {}     # proxied pages are fetched once per run (PROXY_SHARED_FETCH)
    shared_due = {}
    for venue, scraper in venues.items():
        region = venue_to_region[venue]
        # A venue named on the command line fetches everything, past pages included
        utils.FORCE_PAST_PAGES = bool(selected_venues and venue in selected_venues)
        # Proxied venues are skipped between refreshes to stay inside the
        # ZenRows allowance (their existing data is kept). Naming a venue
        # explicitly, or a dev run, always scrapes it.
        if env == 'prod' and venue in PROXIED_VENUES and not (selected_venues and venue in selected_venues) \
                and utils.ZENROWS_API_KEY:
            if utils.PROXY_EXHAUSTED:
                logging.warning(f"[{region}] Skipping {venue}: the ZenRows account is out of credits; existing data kept.")
                continue
            if not proxy_due_this_run(region, venue, shared_due):
                logging.info(f"[{region}] Skipping {venue}: refreshed recently (this venue refreshes about every {utils.proxy_refresh_days(venue)} days); existing data kept.")
                continue
        logging.info(f"[{region}] Starting scrape for {venue}")
        utils.reset_fetch_log()
        stored_before = len(processing._processed_this_run)
        for s in (scraper if isinstance(scraper, list) else [scraper]):
            try:
                s(env=env, region=region)
            except Exception as e:
                logging.exception(f"[{region}] Scraper crashed for {venue}; continuing with the next venue")
                failed.append((region, venue, f"{type(e).__name__}: {e}"))
        if env == 'prod' and len(processing._processed_this_run) == stored_before:
            # nothing stored: say what the pages it fetched really were, so a block or an empty shell can be told from a venue
            # between shows (WEBSITE-123)
            logging.warning(f"[{region}] {venue} stored no events; fetched {utils.fetch_summary()}")
        logging.info(f"[{region}] Finished scrape for {venue}")
    utils.PROXY_PAGE_CACHE = None

    if env == 'prod' and write_summary:
        # Give image-less current and upcoming events a picture from their own page (images.py).
        # Never lets a failure here lose the scraped data.
        try:
            added = images.enrich_missing_images(selected_regions)
            # (The console log only prints INFO lines containing words like "Finished"; see config.InfoFilter.)
            logging.info(f"Finished looking for event pictures: opened {added['checked']} event pages, "
                         f"added {len(added['added'])}, dropped {len(added['dropped'])} pictures shared by several shows")
        except Exception:
            logging.exception("Adding event images failed")
        # Give description-less current and upcoming events a description from their own page
        # (descriptions.py, WEBSITE-115). Same rule: never lets a failure here lose the scraped data.
        try:
            described = descriptions.enrich_missing_descriptions(selected_regions)
            logging.info(f"Finished looking for event descriptions: opened {described['checked']} event pages, "
                         f"added {len(described['added'])}, dropped {len(described['dropped'])} texts shared by several shows, "
                         f"looked up {described['shared']} events on shared listing pages through their cards, "
                         f"fetched {described['proxied']} paid-proxy pages (about {described['credits']} ZenRows credits"
                         + (f", {described['js_retries']} of them fetched again with js_render" if described['js_retries'] else "") + ")")
            if described['failed']:
                logging.warning(f"{described['failed']} paid-proxy event pages could not be fetched for their descriptions; "
                                f"they are asked for again on the next run (two in a row stop the proxied pass for the day)")
        except Exception:
            logging.exception("Adding event descriptions failed")
        # Swap heavy original pictures for small copies so pages load quickly
        try:
            shrunk = images.shrink_heavy_images(selected_regions)
            logging.info(f"Finished shrinking heavy pictures: measured {shrunk['checked']}, made {len(shrunk['shrunk'])} "
                         f"smaller ({sum(s[3] for s in shrunk['shrunk']) // 1_000_000} MB of originals)")
        except Exception:
            logging.exception("Shrinking heavy images failed")
        # Record which events still have no picture of their own (IMAGE_AUDIT.md)
        try:
            image_audit.write_report()
        except Exception:
            logging.exception("Writing the image audit failed")

        # Load dbs and regions
        dbs = {region: load_db(db_file) for region, db_file in DB_FILES.items()}
        
        # Update the event phases for each db
        for region, db in dbs.items():
            update_event_phases(db, region)
        
        # Flag problems a human should look at. Failures here must never abort
        # the run or lose the scraped data.
        try:
            stale_venues = find_stale_venues()
            coverage, undescribed = find_description_gaps()
            report_scraper_health(failed, stale_venues, find_unseen_events(stale=stale_venues), coverage, undescribed)
        except Exception:
            logging.exception("Scraper health check failed")
        try:
            check_manual_events()
        except Exception:
            logging.exception("Manual-event check failed")

        # Count the venues and events
        event_count = sum(len(events) for db in dbs.values() for events in db.values())
        venue_count = sum(len(db) for db in dbs.values())
        logging.info("Database contains {:,} venues and {:,} events".format(venue_count, event_count))
        
        # Capture the execution time and convert to minutes and seconds
        execution_time_s = round(time.time() - start_time, 1)
        minutes = int(execution_time_s // 60)
        seconds = int(execution_time_s % 60)
        logging.info(f"Scraping took {minutes} min, {seconds} sec")
        
        # Record the number of venues and events in the db
        file_path = 'docs/data/db_size.csv'
        df = pd.DataFrame([{
            "timestamp": pd.Timestamp.now(),
            "num_venues": venue_count,
            "num_events": event_count,
            "scrape_time_s": execution_time_s,
            "regions": ','.join(selected_regions) if selected_regions else ','.join(dbs.keys())
        }])
        # Check if the file exists
        if os.path.exists(file_path):
            # File exists, append without writing the header
            df.to_csv(file_path, mode='a', header=False, index=False)
        else:
            # File does not exist, write with the header
            df.to_csv(file_path, mode='w', header=True, index=False)
        logging.info("Database size recorded")

    logging.info("Finished")
    return failed

def parse_args(argv=None):
    """Command-line options. With none, every region and venue is scraped, as CI does."""
    venues, venue_to_region = get_venue_scrapers()
    regions = sorted(set(venue_to_region.values()))
    parser = argparse.ArgumentParser(
        description="Scrape exhibitions and update docs/data/<region>_events.json.",
        epilog="Venue names contain spaces, so quote them. Naming a venue with --venues "
               "always scrapes it, even a ZenRows-proxied one that isn't due for a refresh yet.")
    parser.add_argument('--regions', nargs='+', metavar='REGION', help=f"only these regions ({', '.join(regions)})")
    parser.add_argument('--venues', nargs='+', metavar='VENUE', help="only these venues")
    parser.add_argument('--skip-venues', nargs='+', metavar='VENUE', help="skip these venues")
    parser.add_argument('--env', choices=['prod', 'dev'], default='prod',
                        help="'dev' logs what each scraper finds without writing any data (default: prod)")
    parser.add_argument('--no-summary', action='store_true',
                        help="skip the end-of-run phase update, health checks and db_size.csv entry")
    args = parser.parse_args(argv)

    # Reject unknown names up front: a typo here would otherwise just scrape nothing.
    for flag, names, valid in (('--regions', args.regions, regions),
                               ('--venues', args.venues, list(venues)),
                               ('--skip-venues', args.skip_venues, list(venues))):
        unknown = [n for n in (names or []) if n not in valid]
        if unknown:
            parser.error(f"{flag}: unknown {', '.join(map(repr, unknown))}. Choose from: {', '.join(valid)}")
    return args

if __name__ == "__main__":
    args = parse_args()
    # Exit non-zero if any scraper crashed so the CI run goes red (and emails),
    # after all the other scrapers have run and their data has been saved.
    sys.exit(1 if main(env=args.env, selected_regions=args.regions, selected_venues=args.venues,
                       skip_venues=args.skip_venues, write_summary=not args.no_summary) else 0)