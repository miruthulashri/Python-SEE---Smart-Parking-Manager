
import math
from django.utils import timezone
from django.contrib import messages
from django.db import transaction
from django.db.models import Prefetch
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from datetime import timedelta

from .models import LoginAttempt, ParkingSlot, ParkingRecord

def login_view(request):

    if request.user.is_authenticated:
        if request.user.is_staff:
            return redirect('manager_dashboard')
        return redirect('attendant_dashboard')

    error = ""

    if request.method == 'POST':

        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        attempt, created = LoginAttempt.objects.get_or_create(
            username=username
        )

        if attempt.locked_until and attempt.locked_until > timezone.now():

            error = "Account locked. Try again after 15 minutes."

        else:

            if attempt.locked_until:
                attempt.failed_attempts = 0
                attempt.locked_until = None
                attempt.save()

            user = authenticate(
                request,
                username=username,
                password=password
            )

            if user is not None:

                attempt.failed_attempts = 0
                attempt.locked_until = None
                attempt.save()

                login(request, user)

                if user.is_staff:
                    return redirect('manager_dashboard')

                return redirect('attendant_dashboard')

            else:

                attempt.failed_attempts += 1

                if attempt.failed_attempts >= 3:

                    attempt.locked_until = (
                        timezone.now() + timedelta(minutes=15)
                    )

                    error = "Three failed attempts! Login blocked for 15 minutes."

                else:

                    remaining = 3 - attempt.failed_attempts

                    error = f"Invalid username or password. {remaining} attempts remaining."

                attempt.save()

    return render(request, 'login.html', {'error': error})



@login_required
def attendant_dashboard(request):

    if request.user.is_staff:
        return redirect('manager_dashboard')

    active_records = ParkingRecord.objects.filter(
        exit_time__isnull=True
    )

    slots = ParkingSlot.objects.prefetch_related(
        Prefetch(
            'parking_records',
            queryset=active_records,
            to_attr='active_records'
        )
    ).order_by('slot_number')

    total_slots = ParkingSlot.objects.count()

    free_slots = ParkingSlot.objects.filter(
        is_occupied=False
    ).count()

    occupied_slots = ParkingSlot.objects.filter(
        is_occupied=True
    ).count()

    context = {
        'slots': slots,
        'total_slots': total_slots,
        'free_slots': free_slots,
        'occupied_slots': occupied_slots,
    }

    return render(request, 'attendant.html', context)


@login_required
def manager_dashboard(request):

    if not request.user.is_staff:
        return redirect('attendant_dashboard')

    parked_vehicles = ParkingRecord.objects.filter(
        exit_time__isnull=True
    ).select_related('slot').order_by('-entry_time')

    total_slots = ParkingSlot.objects.count()

    free_slots = ParkingSlot.objects.filter(
        is_occupied=False
    ).count()

    occupied_slots = ParkingSlot.objects.filter(
        is_occupied=True
    ).count()

    context = {
        'parked_vehicles': parked_vehicles,
        'total_slots': total_slots,
        'free_slots': free_slots,
        'occupied_slots': occupied_slots,
    }

    return render(request, 'manager.html', context)


def logout_view(request):

    logout(request)

    return redirect('login')


@login_required
def vehicle_entry(request):

    if request.user.is_staff:
        return redirect('manager_dashboard')

    if request.method == 'POST':

        vehicle_number = request.POST.get(
            'vehicle_number', ''
        ).strip().upper()

        vehicle_type = request.POST.get('vehicle_type', '')

        if not vehicle_number:

            messages.error(request, "Please enter the vehicle number.")

        elif vehicle_type not in ['CAR', 'BIKE']:

            messages.error(request, "Please select a valid vehicle type.")

        elif ParkingRecord.objects.filter(
            vehicle_number__iexact=vehicle_number,
            exit_time__isnull=True
        ).exists():

            messages.error(request, "This vehicle is already parked.")

        else:

            with transaction.atomic():

                slot = ParkingSlot.objects.select_for_update().filter(
                    vehicle_type=vehicle_type,
                    is_occupied=False
                ).order_by('slot_number').first()

                if slot is None:

                    messages.error(
                        request,
                        "Sorry! No free parking slots available for this vehicle type."
                    )

                else:

                    ParkingRecord.objects.create(
                        vehicle_number=vehicle_number,
                        vehicle_type=vehicle_type,
                        slot=slot
                    )

                    slot.is_occupied = True
                    slot.save(update_fields=['is_occupied'])

                    messages.success(
                        request,
                        f"Vehicle parked successfully in slot {slot.slot_number}."
                    )

                    return redirect('vehicle_entry')

    return render(request, 'vehicle_entry.html')


@login_required
def vehicle_exit(request):

    if request.user.is_staff:
        return redirect('manager_dashboard')

    record = None

    if request.method == 'POST':

        vehicle_number = request.POST.get(
            'vehicle_number', ''
        ).strip().upper()

        action = request.POST.get('action')

        if not vehicle_number:

            messages.error(request, "Please enter a vehicle number.")

        elif action == 'search':

            record = ParkingRecord.objects.filter(
                vehicle_number__iexact=vehicle_number,
                exit_time__isnull=True
            ).select_related('slot').first()

            if record is None:
                messages.error(
                    request,
                    "No active parking record found for this vehicle."
                )

        elif action == 'exit':

            with transaction.atomic():

                record = ParkingRecord.objects.select_for_update().filter(
                    vehicle_number__iexact=vehicle_number,
                    exit_time__isnull=True
                ).first()

                if record is None:

                    messages.error(
                        request,
                        "Vehicle not found or already exited."
                    )

                else:

                    exit_time = timezone.now()

                    duration = (
                        exit_time - record.entry_time
                    ).total_seconds()

                    hours = max(
                        1,
                        math.ceil(duration / 3600)
                    )

                    charge = min(
                        100,
                        20 + (hours - 1) * 10
                    )

                    slot = ParkingSlot.objects.select_for_update().get(
                        pk=record.slot_id
                    )

                    record.exit_time = exit_time
                    record.charge = charge

                    record.save(
                        update_fields=['exit_time', 'charge']
                    )

                    slot.is_occupied = False

                    slot.save(
                        update_fields=['is_occupied']
                    )

                    messages.success(
                        request,
                        f"Vehicle exited successfully! Parking charge: Rs. {charge}"
                    )

                    return redirect('vehicle_exit')

    return render(
        request,
        'vehicle_exit.html',
        {'record': record}
    )


@login_required
def parking_history(request):

    if not request.user.is_staff:
        return redirect('attendant_dashboard')

    history = ParkingRecord.objects.filter(
        exit_time__isnull=False
    ).select_related('slot').order_by('-exit_time')

    total_vehicles = history.count()

    total_collection = sum(
        record.charge for record in history
    )

    context = {
        'history': history,
        'total_vehicles': total_vehicles,
        'total_collection': total_collection,
    }

    return render(request, 'history.html', context)
