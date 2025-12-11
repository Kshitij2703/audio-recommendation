import streamlit as st
import requests
import pandas as pd

# Configuration
API_URL = "http://localhost:8000"

st.set_page_config(
    page_title="EchoPrint - Music Recommendations & Identification",
    page_icon="🎵",
    layout="wide"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 3rem;
        font-weight: bold;
        text-align: center;
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 2rem;
    }
    .genre-tag {
        display: inline-block;
        padding: 0.25rem 0.75rem;
        border-radius: 15px;
        background: #667eea;
        color: white;
        font-size: 0.8rem;
        margin-right: 0.5rem;
    }
    .confidence-high {
        color: #10b981;
        font-weight: bold;
    }
    .confidence-medium {
        color: #f59e0b;
        font-weight: bold;
    }
    .confidence-low {
        color: #ef4444;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)

# Header
st.markdown('<h1 class="main-header">🎵 EchoPrint Music System</h1>', unsafe_allow_html=True)
st.markdown('<p style="text-align: center; color: #666;">Identify Songs & Get Personalized Recommendations</p>', unsafe_allow_html=True)

# Check API health
try:
    health = requests.get(f"{API_URL}/health", timeout=2).json()
    if not health.get("status") == "healthy":
        st.error("⚠️ API is not healthy. Please check the backend.")
        st.stop()
    
    audio_id_enabled = health.get("audio_identification_enabled", False)
except:
    st.error("❌ Cannot connect to API. Make sure backend is running: `cd backend && python main.py`")
    st.stop()

# Sidebar - Stats
st.sidebar.title("📊 System Stats")
try:
    stats = requests.get(f"{API_URL}/stats").json()
    st.sidebar.metric("Total Tracks", f"{stats['total_tracks']:,}")
    st.sidebar.metric("Genres", stats['total_genres'])
    st.sidebar.metric("Graph Connections", f"{stats['graph_edges']:,}")
    
    # Audio ID status
    if audio_id_enabled:
        fp_status = requests.get(f"{API_URL}/fingerprint-status").json()
        st.sidebar.success("🎤 Audio ID: Enabled")
        st.sidebar.metric("Indexed Tracks", f"{fp_status['tracks_indexed']:,}")
    else:
        st.sidebar.warning("🎤 Audio ID: Disabled")
        with st.sidebar.expander("Enable Audio ID"):
            st.code("cd backend\npython audio_fingerprinting.py")
    
    st.sidebar.subheader("Top Genres")
    for genre_data in stats['top_genres'][:5]:
        st.sidebar.text(f"{genre_data['genre']}: {genre_data['count']}")
except:
    st.sidebar.error("Could not load stats")

# Initialize session state
if 'selected_tracks' not in st.session_state:
    st.session_state['selected_tracks'] = []
if 'selected_track_info' not in st.session_state:
    st.session_state['selected_track_info'] = {}

# Main tabs
if audio_id_enabled:
    tab1, tab2, tab3, tab4 = st.tabs(["🎤 Identify Song", "🎯 Get Recommendations", "🔍 Search Library", "🎲 Random Discovery"])
else:
    tab1, tab2, tab3 = st.tabs(["🎯 Get Recommendations", "🔍 Search Library", "🎲 Random Discovery"])

# TAB 0: Audio Identification (if enabled)
if audio_id_enabled:
    with tab1:
        st.header("🎤 Identify Any Song")
        st.markdown("Upload an audio file and we'll tell you what song it is!")
        
        col1, col2 = st.columns([2, 1])
        
        with col1:
            st.subheader("📁 Upload Audio File")
            uploaded_file = st.file_uploader(
                "Choose an audio file",
                type=['mp3', 'wav', 'ogg', 'm4a', 'flac'],
                help="Upload a recording or audio file to identify"
            )
            
            if uploaded_file is not None:
                st.audio(uploaded_file, format=f'audio/{uploaded_file.type.split("/")[1]}')
                
                if st.button("🔍 Identify This Song", type="primary", use_container_width=True):
                    with st.spinner("🎵 Analyzing audio... This may take 10-20 seconds..."):
                        try:
                            # Send file to API
                            files = {'file': (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}
                            response = requests.post(f"{API_URL}/identify", files=files, timeout=60)
                            
                            if response.status_code == 200:
                                result = response.json()
                                
                                if result['identified']:
                                    match = result['best_match']
                                    
                                    # Display result
                                    st.success("✅ Song Identified!")
                                    
                                    st.markdown("---")
                                    st.markdown("### 🎵 Best Match")
                                    
                                    confidence = match['confidence']
                                    if confidence > 0.15:
                                        conf_class = "confidence-high"
                                        conf_text = "High"
                                    elif confidence > 0.08:
                                        conf_class = "confidence-medium"
                                        conf_text = "Medium"
                                    else:
                                        conf_class = "confidence-low"
                                        conf_text = "Low"
                                    
                                    col_a, col_b = st.columns([3, 1])
                                    with col_a:
                                        st.markdown(f"**{match['title']}**")
                                        st.caption(f"👤 {match['artist']}")
                                        st.markdown(f"<span class='genre-tag'>{match['genre']}</span>", unsafe_allow_html=True)
                                    with col_b:
                                        st.metric("Confidence", conf_text)
                                        st.caption(f"{confidence:.1%}")
                                    
                                    # Add to recommendations
                                    if st.button("➕ Get Similar Songs", use_container_width=True):
                                        st.session_state['selected_tracks'] = [match['track_id']]
                                        st.session_state['selected_track_info'] = {
                                            match['track_id']: match
                                        }
                                        st.success("✅ Added! Go to 'Get Recommendations' tab.")
                                    
                                    # Alternative matches
                                    if result.get('alternative_matches'):
                                        st.markdown("---")
                                        st.markdown("### 🔄 Alternative Matches")
                                        for alt in result['alternative_matches'][:3]:
                                            with st.expander(f"{alt['title']} - {alt['artist']}"):
                                                st.markdown(f"**Genre:** {alt['genre']}")
                                                st.markdown(f"**Confidence:** {alt['confidence']:.1%}")
                                else:
                                    st.warning("⚠️ Could not identify the song")
                                    st.info(result.get('message', 'Try recording a longer clip'))
                            else:
                                error_detail = response.json().get('detail', 'Unknown error')
                                st.error(f"❌ Error: {error_detail}")
                        except requests.exceptions.Timeout:
                            st.error("⏱️ Request timed out. The audio file might be too long or corrupted.")
                        except Exception as e:
                            st.error(f"❌ Error: {str(e)}")
        
        with col2:
            st.subheader("💡 Tips")
            st.markdown("""
            **For best results:**
            - Use clear audio (minimize background noise)
            - 10-30 seconds is ideal
            - Include distinctive parts (chorus, hook)
            - Higher quality = better matching
            
            **Supported formats:**
            - MP3, WAV, OGG
            - M4A, FLAC
            
            **How it works:**
            - Generates audio "fingerprint"
            - Matches against 8,000+ tracks
            - Uses Shazam-like technology
            """)

# TAB: Get Recommendations (adjusted index based on audio ID)
recommendation_tab = tab2 if audio_id_enabled else tab1
with recommendation_tab:
    st.header("Get Personalized Recommendations")
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        search_query = st.text_input("🔍 Search for tracks to add:", placeholder="Enter song title, artist, or genre...")
        
        if search_query:
            with st.spinner("Searching..."):
                results = requests.get(f"{API_URL}/search", params={"query": search_query, "limit": 10}).json()
            
            if results['count'] > 0:
                st.subheader(f"Found {results['count']} tracks:")
                
                for track in results['results']:
                    col_a, col_b = st.columns([4, 1])
                    with col_a:
                        st.markdown(f"**{track['title']}** by {track['artist']}")
                        st.markdown(f"<span class='genre-tag'>{track['genre']}</span>", unsafe_allow_html=True)
                    with col_b:
                        if st.button("➕ Add", key=f"select_{track['track_id']}"):
                            if track['track_id'] not in st.session_state['selected_tracks']:
                                st.session_state['selected_tracks'].append(track['track_id'])
                                st.session_state['selected_track_info'][track['track_id']] = track
                                st.success(f"Added!")
                                st.rerun()
            else:
                st.info("No tracks found. Try a different search term.")
    
    with col2:
        st.subheader("📝 Selected Tracks")
        if st.session_state['selected_tracks']:
            for track_id in st.session_state['selected_tracks']:
                track_info = st.session_state['selected_track_info'][track_id]
                with st.container():
                    st.markdown(f"**{track_info['title']}**")
                    st.caption(f"{track_info['artist']} · {track_info['genre']}")
                    if st.button("❌", key=f"remove_{track_id}"):
                        st.session_state['selected_tracks'].remove(track_id)
                        del st.session_state['selected_track_info'][track_id]
                        st.rerun()
                    st.markdown("---")
            
            if st.button("🗑️ Clear All", use_container_width=True):
                st.session_state['selected_tracks'] = []
                st.session_state['selected_track_info'] = {}
                st.rerun()
        else:
            st.info("No tracks selected yet. Search and add tracks to get recommendations!")
    
    st.markdown("---")
    
    # Recommendation settings
    col1, col2, col3 = st.columns(3)
    with col1:
        method = st.selectbox(
            "🎯 Method",
            ["hybrid", "graph", "embedding"],
            help="Hybrid combines graph and embedding methods for best results"
        )
    with col2:
        top_k = st.slider("📊 Number of results", 5, 30, 10)
    with col3:
        st.write("")  # Spacer
    
    if st.button("✨ Get Recommendations", type="primary", use_container_width=True):
        if not st.session_state['selected_tracks']:
            st.warning("⚠️ Please select at least one track first!")
        else:
            with st.spinner("🎵 Finding similar tracks..."):
                try:
                    response = requests.post(
                        f"{API_URL}/recommendations",
                        json={
                            "track_ids": st.session_state['selected_tracks'],
                            "method": method,
                            "top_k": top_k
                        }
                    )
                    
                    if response.status_code == 200:
                        try:
                            data = response.json()
                            recs = data.get('recommendations', [])
                            
                            st.success(f"✨ Found {len(recs)} recommendations using **{method}** method!")
                            
                            # Display recommendations in a nice format
                            for i, rec in enumerate(recs, 1):
                                with st.container():
                                    col1, col2, col3 = st.columns([0.5, 7, 1.5])
                                    with col1:
                                        st.markdown(f"### {i}")
                                    with col2:
                                        st.markdown(f"**{rec['title']}**")
                                        st.caption(f"👤 {rec['artist']}")
                                        st.markdown(f"<span class='genre-tag'>{rec['genre']}</span>", unsafe_allow_html=True)
                                    with col3:
                                        st.metric("Score", f"{rec['score']:.3f}")
                                    st.markdown("---")
                        except ValueError as e:
                            st.error(f"❌ Invalid response from server: {str(e)}")
                            st.text(f"Response: {response.text[:200]}...")
                    else:
                        st.error(f"❌ Server error: {response.status_code}")
                        try:
                            error_detail = response.json().get('detail', 'Unknown error')
                            st.error(f"Error: {error_detail}")
                        except:
                            st.text(f"Response: {response.text[:200]}...")
                except Exception as e:
                    st.error(f"❌ Connection error: {str(e)}")

# TAB: Search Library
search_tab = tab3 if audio_id_enabled else tab2
with search_tab:
    st.header("🔍 Search Music Library")
    
    col1, col2 = st.columns([3, 1])
    with col1:
        search_term = st.text_input("Search by title, artist, or genre:", key="tab2_search")
    with col2:
        search_limit = st.number_input("Results", 10, 100, 20)
    
    if st.button("🔍 Search", use_container_width=True) or search_term:
        if search_term:
            with st.spinner("Searching..."):
                results = requests.get(f"{API_URL}/search", params={"query": search_term, "limit": search_limit}).json()
            
            if results['count'] > 0:
                st.success(f"Found **{results['count']}** tracks")
                
                # Convert to DataFrame
                df = pd.DataFrame(results['results'])
                df = df.rename(columns={
                    'track_id': 'ID',
                    'title': 'Title',
                    'artist': 'Artist',
                    'genre': 'Genre'
                })
                
                st.dataframe(
                    df,
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        "ID": st.column_config.NumberColumn(width="small"),
                        "Title": st.column_config.TextColumn(width="large"),
                        "Artist": st.column_config.TextColumn(width="medium"),
                        "Genre": st.column_config.TextColumn(width="medium")
                    }
                )
            else:
                st.info("No results found. Try a different search term.")
        else:
            st.warning("⚠️ Please enter a search term")

# TAB: Random Discovery
discovery_tab = tab4 if audio_id_enabled else tab3
with discovery_tab:
    st.header("🎲 Discover Random Tracks")
    
    col1, col2 = st.columns(2)
    
    with col1:
        # Get genres
        try:
            genres_response = requests.get(f"{API_URL}/genres")
            if genres_response.status_code == 200:
                genres = ["All Genres"] + genres_response.json()['genres']
                selected_genre = st.selectbox("Filter by genre", genres)
            else:
                selected_genre = "All Genres"
        except:
            selected_genre = "All Genres"
            st.error("Could not load genres")
    
    with col2:
        num_random = st.slider("Number of tracks", 5, 50, 10)
    
    if st.button("🎲 Get Random Tracks", use_container_width=True):
        params = {"limit": num_random}
        if selected_genre != "All Genres":
            params["genre"] = selected_genre
        
        with st.spinner("Loading random tracks..."):
            try:
                response = requests.get(f"{API_URL}/random-tracks", params=params)
                
                if response.status_code == 200:
                    tracks = response.json()['tracks']
                    
                    st.success(f"🎉 Here are **{len(tracks)}** random tracks:")
                    
                    for track in tracks:
                        with st.container():
                            col1, col2 = st.columns([4, 1])
                            with col1:
                                st.markdown(f"**{track['title']}**")
                                st.caption(f"👤 {track['artist']} · 🎵 {track['genre']}")
                            with col2:
                                if st.button("Get Similar", key=f"similar_{track['track_id']}"):
                                    st.session_state['selected_tracks'] = [track['track_id']]
                                    st.session_state['selected_track_info'] = {track['track_id']: track}
                                    st.info("Track added! Go to 'Get Recommendations' tab.")
                            st.markdown("---")
                else:
                    st.error("Error loading tracks")
            except Exception as e:
                st.error(f"Connection error: {str(e)}")

# Footer
st.markdown("---")
stats_dict = stats if 'stats' in locals() else {}
total_tracks = stats_dict.get('total_tracks', 0)
graph_edges = stats_dict.get('graph_edges', 0)

features_text = "Audio Identification & " if audio_id_enabled else ""

st.markdown(f"""
<div style='text-align: center; color: #666; padding: 2rem 0;'>
    <p><strong>EchoPrint v2.0</strong> | Music {features_text}Recommendation System</p>
    <p>Powered by Neural Audio Fingerprinting & Graph Networks</p>
    <p style='font-size: 0.8rem; margin-top: 1rem;'>
        Using {total_tracks:,} tracks · {graph_edges:,} connections
    </p>
</div>
""", unsafe_allow_html=True)